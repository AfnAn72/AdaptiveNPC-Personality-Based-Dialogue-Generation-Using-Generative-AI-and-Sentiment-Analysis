import json
import math
import random
import re
from collections import Counter
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Protocol


DATA_DIRECTORY = Path(__file__).resolve().parent


def _load_string_data(path: Path, name: str) -> dict[str, tuple[str, ...]]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise RuntimeError(f"Missing {name} data file: {path}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Invalid JSON in {name} data file: {path}") from error

    if not isinstance(raw, dict):
        raise RuntimeError(f"{name} data must be a JSON object")

    loaded: dict[str, tuple[str, ...]] = {}
    for key, values in raw.items():
        if (
            not isinstance(key, str)
            or not isinstance(values, list)
            or not values
            or not all(isinstance(value, str) and value.strip() for value in values)
        ):
            raise RuntimeError(f"{name} data contains an invalid entry: {key}")
        loaded[key] = tuple(value.strip() for value in values)
    return loaded


@dataclass(frozen=True)
class NPCCharacter:
    name: str
    title: str
    greeting: str
    voice: str
    speech_rate: int
    responses: dict[str, tuple[str, ...]]


def _load_characters(path: Path) -> dict[str, NPCCharacter]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise RuntimeError(f"Missing NPC character data file: {path}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Invalid JSON in NPC character data file: {path}") from error

    if not isinstance(raw, dict) or not raw:
        raise RuntimeError("NPC character data must be a non-empty JSON object")

    characters: dict[str, NPCCharacter] = {}
    for character_id, profile in raw.items():
        if not isinstance(character_id, str) or not isinstance(profile, dict):
            raise RuntimeError(f"Invalid NPC character entry: {character_id}")
        name = profile.get("name")
        title = profile.get("title")
        greeting = profile.get("greeting")
        voice = profile.get("voice")
        speech_rate = profile.get("speech_rate")
        responses = profile.get("responses")
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(title, str)
            or not title.strip()
            or not isinstance(greeting, str)
            or not greeting.strip()
            or not isinstance(voice, str)
            or not voice.strip()
            or not isinstance(speech_rate, int)
            or isinstance(speech_rate, bool)
            or speech_rate <= 0
            or not isinstance(responses, dict)
        ):
            raise RuntimeError(f"Invalid NPC character profile: {character_id}")
        characters[character_id] = NPCCharacter(
            name=name.strip(),
            title=title.strip(),
            greeting=greeting.strip(),
            voice=voice.strip(),
            speech_rate=speech_rate,
            responses=_load_inline_string_data(
                responses,
                f"NPC character {character_id} response",
            ),
        )
    return characters


def _load_inline_string_data(raw: object, name: str) -> dict[str, tuple[str, ...]]:
    if not isinstance(raw, dict):
        raise RuntimeError(f"{name} data must be a JSON object")

    loaded: dict[str, tuple[str, ...]] = {}
    for key, values in raw.items():
        if (
            not isinstance(key, str)
            or not isinstance(values, list)
            or not values
            or not all(isinstance(value, str) and value.strip() for value in values)
        ):
            raise RuntimeError(f"{name} data contains an invalid entry: {key}")
        loaded[key] = tuple(value.strip() for value in values)
    return loaded


TRAINING_EXAMPLES = {
    "greeting": (
        "hello",
        "hi there",
        "good morning",
        "well met",
        "greetings traveler",
        "is anyone here",
    ),
    "name": (
        "what is your name",
        "who are you",
        "tell me about yourself",
        "what should I call you",
        "are you the village keeper",
    ),
    "quest": (
        "do you have a quest for me",
        "tell me about a quest",
        "any work available",
        "I am looking for an adventure",
        "can you give me a task",
        "I want to help the village",
        "tell me what needs to be done",
    ),
    "location": (
        "where is the town gate",
        "how do I get to the castle",
        "what places are nearby",
        "where can I find the market",
        "tell me about this village",
        "which road leads to the forest",
    ),
    "trade": (
        "what are you selling",
        "I want to buy a potion",
        "show me your wares",
        "how much does this cost",
        "do you have anything for sale",
        "I would like to trade",
    ),
    "story": (
        "tell me a story",
        "do you know any legends",
        "what happened in the old kingdom",
        "share a tale about this place",
        "have you heard any rumors",
        "tell me something interesting",
    ),
    "thanks": (
        "thank you",
        "thanks for your help",
        "I appreciate it",
        "that was helpful",
        "you have been kind",
    ),
    "farewell": (
        "goodbye",
        "farewell",
        "I must leave",
        "see you later",
        "until next time",
    ),
    "mood": (
        "how are you feeling",
        "are you feeling well",
        "you look tired",
        "are you happy today",
        "how has your day been",
    ),
    "weather": (
        "what is the weather like",
        "is it raining today",
        "will there be a storm",
        "the sky looks cloudy",
        "is it sunny outside",
    ),
    "food": (
        "I am hungry",
        "where can I get dinner",
        "what food do you have",
        "is there an inn nearby",
        "I would like a meal",
    ),
    "smalltalk": (
        "I am bored",
        "tell me a joke",
        "it is a nice day",
        "I like this place",
        "what do you do for fun",
    ),
    "dragons": (
    "tell me about dragons",
    "are there dragons nearby",
    "have you seen a dragon",
),
    "blacksmith": (
    "where is the blacksmith",
    "I need a sword repaired",
    "can I buy armor",
),
    "afnan": (
        "who is afnan",
        ),
    "reyen": (
        "who is reyen",
    ),
}

RESPONSES = {
    "greeting": (
        "Well met, traveler. What brings you to our village?",
        "Good day to you. The road has been quiet, thankfully.",
    ),
    "name": (
        "I am Mira, keeper of this little waystation. Most travelers know me by my stories.",
        "Mira, at your service. I have lived here longer than the old oak by the well.",
    ),
    "quest": (
        "The northern trail has grown dangerous. If you go, speak with the ranger at the gate first.",
        "A merchant lost a parcel on the forest road. Ask around the market if you want to help.",
    ),
    "location": (
        "The market is east of the well, and the forest road begins just beyond the northern gate.",
        "Follow the stone path uphill to the castle. The blacksmith is beside the market.",
    ),
    "trade": (
        "I keep a few maps and travel rations here. The market has a wider selection.",
        "For potions, try the apothecary beside the well. I can point you there.",
    ),
    "story": (
        "They say the old kingdom's bell still rings beneath the lake whenever a storm is near.",
        "Long ago, a lantern was left burning in the northern watchtower. Some say it has never gone out.",
    ),
    "thanks": (
        "You are welcome. May the road treat you kindly.",
        "Glad I could help, traveler.",
    ),
    "farewell": (
        "Safe travels, and keep to the marked paths.",
        "Until we meet again. The village will be here.",
    ),
    "mood": (
        "I am well, thank you. The kettle is warm and the road is quiet.",
        "A little tired, perhaps, but a good conversation always helps.",
    ),
    "weather": (
        "The clouds are gathering over the hills. I would bring a cloak.",
        "It has been clear all morning, though the lake wind can change quickly.",
    ),
    "food": (
        "The inn serves hot stew until sundown. Ask for the rosemary bread too.",
        "You will find the baker near the market. Her honey rolls are worth the wait.",
    ),
    "smalltalk": (
        "When the road is quiet, I like to listen to the wind in the old oak.",
        "A traveling bard once taught me a joke, but I fear I have forgotten the ending.",
    ),
    "unknown": (
        "That's new to me, traveler. Tell me more.",
        "I haven't heard about that before. What do you think?",
    ),
    "dragons": (
    "They say a dragon nests beyond the northern mountains.",
    "I once saw smoke curl over the peaks, but no one believed me.",
),
    "blacksmith": (
    "The blacksmith is beside the market.",
    "Ask Tovin at the forge; he makes the finest blades in town.",
),
     "afnan": (
         "afnan is a boy",
     ),
     "reyen": (
         "reyen is Afnan's friend",
     ),
}

TRAINING_EXAMPLES = _load_string_data(
    DATA_DIRECTORY / "npc_training_data.json",
    "training",
)
RESPONSES = _load_string_data(
    DATA_DIRECTORY / "npc_responses.json",
    "response",
)
NPC_CHARACTERS = _load_characters(DATA_DIRECTORY / "npc_characters.json")

STOP_WORDS = {
    "a", "an", "and", "are", "can", "do", "for", "how", "i", "is", "me",
    "my", "of", "on", "the", "this", "to", "what", "where", "you",
}


def _tokenize(text: str) -> list[str]:
    return [
        word
        for word in re.findall(r"[a-z']+", text.lower())
        if word not in STOP_WORDS
    ]


class LocalKnowledgeBase:
    """Stores user-taught facts in a JSON file for later conversations."""

    _FACT_PATTERN = re.compile(
        r"^(.+?)\s+(?:is|are|was|were|has|have)\s+(.+)$",
        re.IGNORECASE,
    )
    MAX_FACT_LENGTH = 500
    MAX_SUBJECT_LENGTH = 80

    def __init__(self, path: Path) -> None:
        self.path = path
        if self.path.exists():
            facts = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(facts, dict) or not all(
                isinstance(subject, str) and isinstance(fact, str)
                for subject, fact in facts.items()
            ):
                raise ValueError(f"Knowledge file has an invalid format: {self.path}")
            self._facts = facts
        else:
            self._facts: dict[str, str] = {}

    def add_fact(self, fact: str) -> str:
        fact = " ".join(fact.split()).strip(" .!?")
        if len(fact) > self.MAX_FACT_LENGTH:
            raise ValueError(f"A fact must be {self.MAX_FACT_LENGTH} characters or fewer.")
        match = self._FACT_PATTERN.match(fact)
        if not match:
            raise ValueError("Use a fact like: learn: Ju is a girl")

        subject = match.group(1).strip()
        if not subject:
            raise ValueError("A fact must include a subject.")
        if len(subject) > self.MAX_SUBJECT_LENGTH:
            raise ValueError(
                f"A subject must be {self.MAX_SUBJECT_LENGTH} characters or fewer."
            )

        self._facts[subject.casefold()] = fact
        temporary_path = self.path.with_name(f"{self.path.name}.tmp")
        temporary_path.write_text(
            json.dumps(self._facts, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary_path.replace(self.path)
        return fact

    def find_fact(self, query: str) -> str | None:
        normalized_query = query.casefold()
        for subject in sorted(self._facts, key=len, reverse=True):
            if re.search(rf"(?<!\w){re.escape(subject)}(?!\w)", normalized_query):
                return self._facts[subject]
        return None


class NaiveBayesIntentModel:
    """A small multinomial Naive Bayes classifier trained from example phrases."""

    def __init__(self, examples: dict[str, tuple[str, ...]]) -> None:
        self._word_counts: dict[str, Counter[str]] = {}
        self._word_totals: dict[str, int] = {}
        self._document_counts: Counter[str] = Counter()
        self._vocabulary: set[str] = set()

        for intent, phrases in examples.items():
            counts: Counter[str] = Counter()
            for phrase in (intent, *phrases):
                words = _tokenize(phrase)
                counts.update(words)
                self._vocabulary.update(words)
                self._document_counts[intent] += 1
            self._word_counts[intent] = counts
            self._word_totals[intent] = sum(counts.values())

    def predict_intent(self, text: str) -> str:
        tokens = _tokenize(text)
        normalized_text = " ".join(tokens)
        for intent in self._document_counts:
            if normalized_text == " ".join(_tokenize(intent)):
                return intent

        words = [word for word in tokens if word in self._vocabulary]
        if not words:
            return "unknown"

        total_documents = sum(self._document_counts.values())
        vocabulary_size = len(self._vocabulary)
        best_intent = "unknown"
        best_score = float("-inf")

        for intent, document_count in self._document_counts.items():
            score = math.log(document_count / total_documents)
            denominator = self._word_totals[intent] + vocabulary_size
            for word in words:
                word_count = self._word_counts[intent][word]
                score += math.log((word_count + 1) / denominator)
            if score > best_score:
                best_intent = intent
                best_score = score

        return best_intent


intent_model = NaiveBayesIntentModel(TRAINING_EXAMPLES)
_last_selected_responses: dict[tuple[str | None, str], str] = {}


def _choose_response(
    responses: tuple[str, ...],
    character_id: str | None,
    intent: str,
) -> str:
    context = (character_id, intent)
    previous_response = _last_selected_responses.get(context)
    available_responses = [
        response for response in responses if response != previous_response
    ]
    if not available_responses:
        available_responses = list(responses)

    response = random.choice(available_responses)
    _last_selected_responses[context] = response
    return response


def generate_npc_dialogue(
    prompt: str,
    knowledge_base: LocalKnowledgeBase | None = None,
    character_id: str | None = None,
) -> str:
    """Classify a player's message and choose a response for that intent."""
    character = None
    if character_id is not None:
        try:
            character = NPC_CHARACTERS[character_id]
        except KeyError as error:
            raise ValueError(f"Unknown NPC character: {character_id}") from error

    if knowledge_base is not None:
        learned_fact = knowledge_base.find_fact(prompt)
        if learned_fact is not None:
            return learned_fact

    intent = intent_model.predict_intent(prompt)
    if intent == "unknown":
        subject = " ".join(prompt.split()).strip(" ?!.")
        if subject:
            if len(subject) > 80:
                subject = subject[:77].rsplit(" ", 1)[0] + "..."
            if character is not None and "unknown" in character.responses:
                response = _choose_response(
                    character.responses["unknown"],
                    character_id,
                    intent,
                )
                return response.format(
                    subject=subject
                )
            if character is None or intent not in character.responses:
                response = _choose_response(
                    (
                        "I haven't heard of '{subject}' before. What can you tell me about it?",
                        "'{subject}' is new to me. Can you share what you know?",
                    ),
                    character_id,
                    intent,
                )
                return response.format(subject=subject)
    responses = (
        character.responses.get(intent, RESPONSES[intent])
        if character is not None
        else RESPONSES[intent]
    )
    return _choose_response(responses, character_id, intent)


class SpeechEngine(Protocol):
    def say(self, text: str) -> None: ...

    def runAndWait(self) -> None: ...

    def stop(self) -> None: ...

    def getProperty(self, name: str) -> object: ...

    def setProperty(self, name: str, value: object) -> None: ...

def _get_speech_engine() -> SpeechEngine:
    return import_module("pyttsx3").init()


class SpeechSynthesizer:
    def __init__(self) -> None:
        self._engine = _get_speech_engine()
        self._default_voice = self._engine.getProperty("voice")
        self._engine.setProperty("volume", 1.0)

    def speak(
        self,
        dialogue: str,
        voice_name: str | None = None,
        speech_rate: int | None = None,
    ) -> None:
        voices = self._engine.getProperty("voices")
        voice_id = self._default_voice
        if voice_name and isinstance(voices, (list, tuple)):
            for voice in voices:
                voice_details = " ".join(
                    (
                        str(getattr(voice, "name", "")),
                        str(getattr(voice, "id", "")),
                    )
                )
                if voice_name.casefold() in voice_details.casefold():
                    voice_id = getattr(voice, "id", voice_id)
                    break
        if voice_id is not None:
            self._engine.setProperty("voice", voice_id)
        if speech_rate is not None:
            self._engine.setProperty("rate", speech_rate)
        self._engine.say(dialogue)
        self._engine.runAndWait()

    def stop(self) -> None:
        self._engine.stop()


def speak_dialogue(
    dialogue: str,
    voice_name: str | None = None,
    speech_rate: int | None = None,
) -> None:
    synthesizer = SpeechSynthesizer()
    try:
        synthesizer.speak(dialogue, voice_name, speech_rate)
    finally:
        synthesizer.stop()


def filter_dialogue(dialogue: str) -> str:
    inappropriate_words = ("curse", "offensive")
    for word in inappropriate_words:
        if re.search(rf"\b{re.escape(word)}\b", dialogue, re.IGNORECASE):
            return "[NPC dialogue filtered.]"
    return dialogue


def main() -> None:
    try:
        _get_speech_engine()
    except ModuleNotFoundError as error:
        if error.name != "pyttsx3":
            raise
        voice_available = False
        print("Voice is unavailable. Install it with: python -m pip install pyttsx3")
    else:
        voice_available = True

    knowledge_base = LocalKnowledgeBase(Path(__file__).with_name("npc_knowledge.json"))

    print("\n==============================")
    print("   LOCAL AI NPC DIALOGUE")
    print("Type 'learn: <fact>' to teach the NPC.")
    print("Type 'character: <id>' to switch NPCs: shopkeeper, warrior, wizard.")
    print("Type 'quit' or 'exit' to stop.")
    print("==============================")
    character_id = "shopkeeper"

    while True:
        player_input = input("\nPlayer: ").strip()
        if player_input.lower() in {"quit", "exit"}:
            dialogue = "Safe travels, friend."
            print("\nNPC:", dialogue)
            if voice_available:
                character = NPC_CHARACTERS[character_id]
                speak_dialogue(dialogue, character.voice, character.speech_rate)
            break
        if not player_input:
            continue

        if player_input.casefold().startswith("character:"):
            requested_character = player_input[len("character:"):].strip().casefold()
            if requested_character not in NPC_CHARACTERS:
                available = ", ".join(NPC_CHARACTERS)
                dialogue = f"Unknown NPC. Choose one of: {available}."
            else:
                character_id = requested_character
                dialogue = NPC_CHARACTERS[character_id].greeting
        elif player_input.casefold().startswith("learn:"):
            try:
                learned_fact = knowledge_base.add_fact(player_input[len("learn:"):])
            except ValueError as error:
                dialogue = str(error)
            else:
                dialogue = f"I'll remember: {learned_fact}"
        else:
            dialogue = generate_npc_dialogue(
                player_input,
                knowledge_base,
                character_id=character_id,
            )

        dialogue = filter_dialogue(dialogue)
        print("\nNPC:", dialogue)
        if voice_available:
            speak_dialogue(dialogue)


if __name__ == "__main__":
    main()
