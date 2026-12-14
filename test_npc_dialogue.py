import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from npc_dialogue import (
    LocalKnowledgeBase,
    NaiveBayesIntentModel,
    NPC_CHARACTERS,
    RESPONSES,
    SpeechSynthesizer,
    TRAINING_EXAMPLES,
    filter_dialogue,
    generate_npc_dialogue,
    speak_dialogue,
)


class NaiveBayesIntentModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.model = NaiveBayesIntentModel(TRAINING_EXAMPLES)

    def test_classifies_common_npc_topics(self) -> None:
        self.assertEqual(self.model.predict_intent("Where can I find the market?"), "location")
        self.assertEqual(self.model.predict_intent("Do you have a quest for me?"), "quest")
        self.assertEqual(self.model.predict_intent("What is the weather like?"), "weather")
        self.assertEqual(self.model.predict_intent("I am hungry"), "food")
        self.assertEqual(self.model.predict_intent("smalltalk"), "smalltalk")
        self.assertEqual(self.model.predict_intent("dragons"), "dragons")
        self.assertEqual(self.model.predict_intent("blacksmith"), "blacksmith")
        self.assertEqual(self.model.predict_intent("Where is the blacksmith?"), "blacksmith")

    def test_unknown_words_use_fallback_intent(self) -> None:
        self.assertEqual(self.model.predict_intent("xyzzy blorp"), "unknown")

    def test_unknown_message_is_referenced_in_reply(self) -> None:
        response = generate_npc_dialogue("I found a strange moonstone")
        self.assertIn("strange moonstone", response)

    def test_dialogue_comes_from_the_predicted_intent(self) -> None:
        response = generate_npc_dialogue("Tell me about a quest")
        self.assertIn(response, RESPONSES["quest"])

    def test_same_character_and_intent_do_not_repeat_the_last_reply(self) -> None:
        replies = [
            generate_npc_dialogue("greeting", character_id="shopkeeper")
            for _ in range(4)
        ]

        self.assertTrue(
            all(previous != current for previous, current in zip(replies, replies[1:]))
        )
        self.assertEqual(
            set(replies),
            set(NPC_CHARACTERS["shopkeeper"].responses["greeting"]),
        )

    def test_selected_characters_have_distinct_greetings(self) -> None:
        greetings = {
            character_id: generate_npc_dialogue(
                "hello",
                character_id=character_id,
            )
            for character_id in NPC_CHARACTERS
        }
        self.assertEqual(len(greetings), len(NPC_CHARACTERS))
        for character_id, greeting in greetings.items():
            self.assertIn(
                greeting,
                NPC_CHARACTERS[character_id].responses["greeting"],
            )

    def test_unknown_topic_uses_selected_character_voice(self) -> None:
        replies = {
            character_id: generate_npc_dialogue(
                "moonstone",
                character_id=character_id,
            )
            for character_id in NPC_CHARACTERS
        }
        self.assertEqual(len(set(replies.values())), len(NPC_CHARACTERS))
        self.assertTrue(all("moonstone" in reply for reply in replies.values()))

    def test_unknown_character_is_reported(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown NPC character"):
            generate_npc_dialogue("hello", character_id="not-a-character")

    def test_intent_names_also_return_their_responses(self) -> None:
        self.assertIn(generate_npc_dialogue("smalltalk"), RESPONSES["smalltalk"])
        self.assertIn(generate_npc_dialogue("dragons"), RESPONSES["dragons"])
        self.assertIn(generate_npc_dialogue("blacksmith"), RESPONSES["blacksmith"])

    def test_custom_response_is_selected_from_its_options(self) -> None:
        self.assertIn(generate_npc_dialogue("afnan"), RESPONSES["afnan"])

    def test_each_spoken_reply_gets_a_fresh_speech_engine(self) -> None:
        first_engine = Mock()
        second_engine = Mock()
        speech_module = Mock()
        speech_module.init.side_effect = [first_engine, second_engine]
        with patch("npc_dialogue.import_module", return_value=speech_module):
            speak_dialogue("Well met, traveler.")
            speak_dialogue("Safe travels.")

        self.assertEqual(speech_module.init.call_args_list, [call(), call()])
        first_engine.say.assert_called_once_with("Well met, traveler.")
        first_engine.runAndWait.assert_called_once_with()
        first_engine.stop.assert_called_once_with()
        second_engine.say.assert_called_once_with("Safe travels.")
        second_engine.runAndWait.assert_called_once_with()
        second_engine.stop.assert_called_once_with()

    def test_speech_synthesizer_reuses_engine_for_multiple_replies(self) -> None:
        engine = Mock()
        speech_module = Mock()
        speech_module.init.return_value = engine
        with patch("npc_dialogue.import_module", return_value=speech_module):
            synthesizer = SpeechSynthesizer()
            synthesizer.speak("First reply.")
            synthesizer.speak("Second reply.")
            synthesizer.stop()

        speech_module.init.assert_called_once_with()
        self.assertEqual(
            engine.say.call_args_list,
            [call("First reply."), call("Second reply.")],
        )
        self.assertEqual(engine.runAndWait.call_count, 2)
        engine.stop.assert_called_once_with()

    def test_speech_synthesizer_applies_each_character_voice_and_rate(self) -> None:
        engine = Mock()
        available_voices = [
            SimpleNamespace(id="zira-id", name="Microsoft Zira Desktop"),
            SimpleNamespace(id="david-id", name="Microsoft David Desktop"),
        ]
        engine.getProperty.side_effect = lambda name: {
            "voice": "default-id",
            "voices": available_voices,
        }[name]
        speech_module = Mock()
        speech_module.init.return_value = engine

        with patch("npc_dialogue.import_module", return_value=speech_module):
            synthesizer = SpeechSynthesizer()
            for character in NPC_CHARACTERS.values():
                synthesizer.speak(
                    character.greeting,
                    character.voice,
                    character.speech_rate,
                )
            synthesizer.stop()

        self.assertIn(call("voice", "zira-id"), engine.setProperty.call_args_list)
        self.assertEqual(
            engine.setProperty.call_args_list.count(call("voice", "david-id")),
            2,
        )
        for character in NPC_CHARACTERS.values():
            self.assertIn(
                call("rate", character.speech_rate),
                engine.setProperty.call_args_list,
            )
        self.assertEqual(engine.say.call_count, len(NPC_CHARACTERS))

    def test_filter_matches_whole_words_case_insensitively(self) -> None:
        self.assertEqual(filter_dialogue("That is offensive."), "[NPC dialogue filtered.]")
        self.assertEqual(filter_dialogue("The cursewood is nearby."), "The cursewood is nearby.")


class LocalKnowledgeBaseTests(unittest.TestCase):
    def test_learned_facts_persist_and_answer_later_queries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "npc_knowledge.json"
            knowledge_base = LocalKnowledgeBase(path)
            knowledge_base.add_fact("Ju is a girl")

            reloaded_knowledge_base = LocalKnowledgeBase(path)
            self.assertEqual(
                generate_npc_dialogue("Who is Ju?", reloaded_knowledge_base),
                "Ju is a girl",
            )

    def test_learning_requires_a_subject_and_relation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            knowledge_base = LocalKnowledgeBase(Path(directory) / "npc_knowledge.json")
            with self.assertRaisesRegex(ValueError, "Use a fact like"):
                knowledge_base.add_fact("Ju")

    def test_learning_rejects_oversized_facts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            knowledge_base = LocalKnowledgeBase(Path(directory) / "npc_knowledge.json")
            with self.assertRaisesRegex(ValueError, "500 characters"):
                knowledge_base.add_fact("Ju is " + "x" * 500)


if __name__ == "__main__":
    unittest.main()
