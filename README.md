# AI NPC Dialogue

A local Python application for generating NPC dialogue. It includes a desktop chat interface, character profiles, intent classification, editable JSON dialogue and knowledge data, and optional offline text-to-speech.

## Requirements

- Python 3.10 or later
- Tkinter for the desktop interface

Install the Python dependency:

```bash
python -m pip install -r requirements.txt
```

## Run

On Windows, double-click `run.bat`, or start the interface from a terminal:

```bash
python npc_ui.py
```

To use the command-line interface instead:

```bash
python npc_dialogue.py
```

## Tests

Run the test suite with:

```bash
python -m unittest -v
```

Character profiles, responses, training examples, and knowledge are stored in the JSON files in the project folder.
