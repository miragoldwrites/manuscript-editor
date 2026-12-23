# Manuscript Editor

**by [Mira Gold's Writing Forge™](https://miragoldswritingforge.com)**

A free, local editor for fiction manuscripts. Import a book, check where the chapters split, then run AI edit passes and steam passes chapter by chapter, using free local models or your own API keys. Every change comes back as a suggestion you accept or reject one paragraph at a time, and every version is kept.

Made for working novelists, especially romance and fiction authors who write in series and want help with the editing grind without losing their voice.

---

## What it does

- **Import** a `.docx`, `.txt` or `.md` manuscript. Chapters are found from headings like "Chapter 1", "CHAPTER ONE", "Prologue", "ONE", "One: Title", "1. Title" and "IV", plus Word heading styles and Markdown headings. If the line after a heading is a name, it becomes the chapter's POV.
- **Fix chapter splits in a click:** chapters that look like several chapters stuck together are flagged, with **Find chapters inside**. Or point at one real heading and the editor finds every heading written the same way.
- **Story bible** (genre, POV style, tense, heat ceiling, characters, allowed dynamics, hard limits, style rules) sent with every pass so the model stays on-book.
- **Continuity:** each chapter's summary goes along with the next chapter's passes.
- **Edit passes:** line edit, copy edit, AI-ism strip, scene breaks → transitions, remove narrator intrusion, fix misplaced modifiers and question tags, expand a chapter while staying in the scene, dramatize summarized action, developmental notes, or your own instruction. Run them on one chapter or many.
- **Steam passes:** deepen a selected passage, insert a new beat at your cursor, or raise the heat across a whole chapter, on a 1 (Sweet) to 5 (Scorching) scale that never goes above the book's ceiling.
- **Review screen:** tick or untick each change before applying it. It also highlights stock AI phrases the model added and warns about new character names.
- **History:** every apply, manual edit, split and merge saves a snapshot, and your original import is always kept.
- **Repetition report** (top right): pick one book or a whole series from your projects, or add files, and see which words, phrases and habits repeat in each book and chapter. Click a chapter to read the lines, then **Edit** to open that line in the editor. **Words to keep** are the ones your story needs; **Words to watch** are your own crutches. It is counted on your computer: no AI, no cost.
- **Export** a manuscript-format `.docx` (Georgia, 1.5 spacing, first-line indents, chapter and POV headings, page breaks), or `.md` / `.txt`.
- **Model picker help:** for each pass it rates the model you've chosen and suggests better fits from the models you actually have, marking which are free.

---

## Download the app (easiest)

No Python, no Terminal. Download, install, and open it like any other app.

| Your computer | Download |
|---|---|
| **Mac with Apple Silicon** (M1, M2, M3, M4; most Macs from 2020 on) | [⬇ Download for Mac (Apple Silicon)](https://github.com/miragoldwrites/manuscript-editor/releases/latest/download/ManuscriptEditor-mac-apple-silicon.dmg) |
| **Mac with Intel** (older Macs) | [⬇ Download for Mac (Intel)](https://github.com/miragoldwrites/manuscript-editor/releases/latest/download/ManuscriptEditor-mac-intel.dmg) |
| **Windows 10 or 11** | [⬇ Download for Windows](https://github.com/miragoldwrites/manuscript-editor/releases/latest/download/ManuscriptEditor-windows-setup.exe) |

Not sure which Mac you have? Click the Apple menu → **About This Mac**. "Chip: Apple M…" means Apple Silicon. "Processor: … Intel" means Intel. All versions are also on the [Releases page](https://github.com/miragoldwrites/manuscript-editor/releases/latest).

**Mac:** open the downloaded `.dmg` and drag **Manuscript Editor** into **Applications**. The first time you open it, macOS says it can't verify the app, because the app isn't signed by Apple yet. Click **Done**, then open **System Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to Manuscript Editor. Confirm, and it opens. You only have to do this once.

**Windows:** run the downloaded installer. If Windows shows "Windows protected your PC," click **More info → Run anyway**. It installs for your user only (no admin password needed) and adds the app to the Start menu.

The app opens in its own window. Your books, keys and settings are stored in the same data folder as the source version, so you can switch between them anytime. When a new version is out, the app shows a banner with a link to the new download.

Prefer to run it from the source code (or want automatic updates through Git)? Follow the steps below instead.

## Run from source

### What you need

- A **Mac** or a **Windows PC** (Linux works too, using the Mac steps)
- **Python 3.11 or newer.** Check by opening Terminal (Mac) or Command Prompt (Windows) and typing `python3 --version` (Mac) or `py --version` (Windows). If you don't have it, install it from [python.org](https://www.python.org/downloads/). **On Windows, tick "Add python.exe to PATH" on the first screen of the installer.**
- **Git** (recommended, so you get updates). Macs prompt you to install it the first time you type `git` in Terminal. On Windows, install it from [git-scm.com](https://git-scm.com/download/win) and accept the default options.
- **A model**, either:
  - a free local one in [LM Studio](https://lmstudio.ai) or [Ollama](https://ollama.com) (nothing leaves your computer), or
  - an API key from a provider such as Google Gemini (has a free tier), Groq (free tier), NVIDIA (free developer tier), OpenRouter (some free models), Anthropic, OpenAI or xAI.

### Install on a Mac

Open **Terminal** and paste these lines one at a time:

```bash
cd ~/Documents
git clone https://github.com/miragoldwrites/manuscript-editor.git
cd manuscript-editor
bash start.sh
```

The first start sets itself up, which takes about a minute. Then the editor opens in your browser at **http://localhost:8790**. Leave the Terminal window open while you work. Closing it stops the app.

**No Git?** Click the green **Code** button on this page → **Download ZIP**, unzip it, move the folder to Documents, rename it `manuscript-editor`, then open Terminal and run `cd ~/Documents/manuscript-editor` and `bash start.sh`. You won't get automatic updates this way. To update, download the ZIP again. Your work isn't stored in the app folder, so replacing the folder is safe.

### Install on Windows

Open **Command Prompt** (press the Windows key, type `cmd`, press Enter) and paste these lines one at a time:

```bat
cd %USERPROFILE%\Documents
git clone https://github.com/miragoldwrites/manuscript-editor.git
cd manuscript-editor
start.bat
```

The first start sets itself up, which takes about a minute, then opens the app in your browser at **http://localhost:8790**. Leave the black Command Prompt window open while you work. Closing it stops the app.

**No Git?** Click the green **Code** button on this page → **Download ZIP**, unzip it, move the folder to Documents, rename it `manuscript-editor`, and double-click **`start.bat`** inside it.

If Windows shows "Windows protected your PC" the first time, click **More info → Run anyway**. You only have to do this once.

### Start it again later

**Mac:** double-click **`Manuscript Editor.command`** in the app folder. It checks for updates, then opens the editor.

The first time, macOS may say it can't verify the file. Right-click it → **Open** → **Open**. You only have to do this once.

**Windows:** double-click **`start.bat`** in the app folder. It checks for updates, then opens the app.

### Restart after an update

When a newer version is out, the app shows a small banner saying so. If you installed with Git, restarting gets it. If you installed from a ZIP, the banner links to the new download.


1. In the Terminal (Mac) or Command Prompt (Windows) window, press **Ctrl+C** (on Windows, type `Y` and press Enter when it asks to terminate)
2. Run `bash start.sh` (Mac) or `start.bat` (Windows)
3. Refresh the browser tab (**Cmd+Shift+R** on Mac, **Ctrl+Shift+R** on Windows)

## First-time setup

1. **Settings → Local server:** if you use LM Studio or Ollama, pick it, then click **Test** to list the models you have loaded.
2. **Settings → API keys:** paste a key for any cloud provider you want to use.
3. **Model routing:** choose a model for **Editing**, **Steam** and **Summaries**. Each one can be local or cloud.

---

## Try it with the example manuscript

`examples/sample-manuscript.md` is a short, made-up three-chapter story with a few problems planted in it on purpose.

1. On the home screen, import `examples/sample-manuscript.md`. You'll see three chapters, with Nora and Callum picked up as POV characters. Click to create the project.
2. Fill in the **Story bible**, for example: genre *Small-town romance*, POV *Dual first person, alternating*, tense *Past*, heat ceiling *2*.
3. Click **Summarize all chapters**.
4. Open **Chapter 1** → **Edit** tab → **Remove narrator intrusion**. It finds lines where the narrator steps out of the moment, such as "I want to be honest…", "I found out later…" and "Of course it was still running.", and rewrites only those paragraphs. Chapter 3 has a memory-framing line too ("That's the thing I remember most…").
5. Try **Replace scene breaks with transitions** on Chapter 1 (it has a `***` break), and **Fix misplaced modifiers & question tags** on Chapter 2 (look for the floorboards walking back from the window, and a question tagged "said").
6. Review each change, tick the ones you want, and click **Apply selected**. Open **History** to see that the original is still there.

---

## Importing a book and fixing the chapters

When you import a manuscript, the editor shows every chapter it found **before** it creates the project. Look over this list first. It's the easiest place to fix anything.

- **Each chapter shows its word count and the start of its text.** Click **Read full chapter** to see all of it.
- **A chapter much longer than the others is flagged in red:** "much longer than the others: may be more than one chapter." This usually means a heading was missed and two or three chapters got stuck together. Click **Find chapters inside**. The editor lists the lines inside it that look like headings, with the likely ones already ticked. Tick the right ones and click **Split at ticked lines**. Each ticked line becomes the new chapter's title.
- **Headings in a style the editor doesn't know?** Click **Read full chapter**, hover over a real heading (your "Chapter Two" line, say) and click **This is a chapter heading**. The editor learns that style, finds every heading written the same way and re-splits the whole book. Ordinary sentences that happen to start the same way are skipped.
- **No headings found at all?** The book is cut into pieces of about 3,000 words named **Section 1, 2, 3…**, with a warning at the top. These are *not* your chapters. Use the two tools above, or **Split…** and **Merge with next**, to fix them.
- **Split…** cuts a chapter in two at any paragraph you pick. **Merge with next**, **Delete** and renaming work as you'd expect.
- **Fixing it later:** after the project is created, **Chapter ▾ → Split / Merge** still works, but the import list is the quickest place.

**Tip:** the editor finds chapters most reliably when each heading is on its own line ("Chapter Two" or "Chapter 2: The Rope"), not run into the first sentence with a line break.

## How to use it

You can start from a whole manuscript, or click **+ Start an empty book** on the home screen and add chapters as you go.

**Chapters**
- **Add chapters anywhere:** hover between two chapters in the sidebar and click **+ add here**, use **+ Add chapter at the end**, or **Chapter ▾ → Add chapter before / after**. Add an empty chapter, paste text, or bring in a file (one chapter, or several found by their headings).
- **Reorder:** drag chapters in the sidebar, or use **Chapter ▾ → Move up / down**.
- **Fix the splits:** rename, merge, split at any paragraph, or delete.
- **Revised manuscript:** **Update from file** matches chapters by title or chapter number. Changed chapters come in as suggestions to review (or are applied right away, if you choose), new chapters are added in place, and chapters that aren't in the file are left alone. Everything you had is kept in History.

**Edit tab**
- **Line edit** and **Copy edit**
- **Strip AI-isms:** replaces stock phrases with specific prose and leaves every other sentence alone
- **Replace scene breaks with transitions**
- **Remove narrator intrusion:** finds lines like "I found out later", "I want to be honest", "I remember…" and "Of course she did", first with a pattern list and then with a model read that catches reworded ones, and rewrites only the paragraphs that contain them. Dialogue is left alone. Anything you type in the instruction box is added to what it looks for.
- **Fix misplaced modifiers & question tags:** changes questions tagged "said" to "asked", then has a model find dangling or misplaced modifiers and subjects buried far from their verbs. Each fix is an exact sentence swap checked against your text, and deliberate fragments are left alone.
- **Expand chapter (stay in the scene):** deepens the beats already there with sensory detail, interiority and in-between moments, never adding events, characters, places or time jumps. Type a target like "expand to 3,000 words" in the instruction box.
- **Dramatize:** turns summarized fights, chases, arguments and "I won't describe it" passages into full on-page scenes.
- **Developmental notes**, or **your own instruction**

**Steam tab**
- **Expand selection:** select a passage and the model deepens it.
- **Insert at cursor:** the model writes a new beat at the paragraph break nearest your cursor.
- **Whole chapter:** raises the heat across the chapter.
- **Several chapters at once:** **Run a pass on many chapters → Steam: whole chapter**, tick the chapters, set heat, direction and how much longer each should get, and click Run. They run one at a time in book order, and each comes back as suggestions to review.

**Saved prompts:** the Edit and Steam tabs each have a *Saved prompts* list. Pick one to fill the box, or type your own and click *Save*. They're shared across all your books.

---

## Models: what to know

**Settings → Model routing** picks a provider and model for each job (Editing, Steam, Summaries), with optional Temperature, Max tokens and **Thinking**.

- **Long chapters on local models:** before a whole-chapter pass on a local model, the editor asks LM Studio how much context the model was loaded with. If the chapter won't fit, it edits the chapter in parts of a few hundred words, each with the text around it for continuity, and joins them back together. You can turn this on for every model in **Settings → Long chapters**.
- **Length rules:** edits are told to keep the chapter's length, and steam is told to make it longer. Steam that comes back shorter gets a warning before you review it.
- **No cut-off edits:** when a reply hits the model's output limit, the editor asks the model to continue exactly where it stopped and stitches the pieces together. If a reply or scene comes back empty, it tries once more with more room. This works for cloud and local models.
- **Cloud calls** handle pacing, retries and each model's own settings.
- **Local calls** stream, so you can watch the chapter being written.
- **Thinking models** (names with qwen3, r1, gpt-oss, reasoning, thinking and similar) reason silently before writing, and that reasoning uses up the same output allowance. The **Thinking** setting in Model routing controls this for local models:
  - **Off** (default): fastest, and avoids empty or cut-off edits. Best for line edits, copy edits and steam.
  - **Low**: a little reasoning, with extra room added for it. Try it if edits feel shallow.
  - **Medium / High**: slow on most computers. Mainly for developmental notes.
  The editor recognizes common thinking models by name and shows a suggestion under them. If a model spends its whole allowance thinking anyway, the editor retries with thinking off.
- **Ollama:** the editor talks to Ollama through its own interface, so the **Ollama context window** setting (default 24,576) is really used. It must fit the chapter going in and the rewrite coming out. On a computer with 16 GB of memory or less, if Ollama runs out of memory, try 16,384 or a smaller model.
- **LM Studio:** set the context length when you load the model. The editor reads it automatically.
- **Slow computers:** **Settings → Local models → Local model timeout** is how long the editor waits for a local model to start answering and between words. The default is 900 seconds. Older or Intel Macs running a long chapter may need 1,800 or more. The editor keeps the connection alive while it waits, so long waits are fine.
- **Explicit scenes:** hosted APIs generally refuse or tone down explicit content. Route **Steam** to a local model if you write open-door romance.
- The model suggestions are rules of thumb. Test one scene before running a whole book.

## Quotes

**Settings → Quotes** sets the quote style for every AI result: **Keep as the model writes them**, **Curly (smart) quotes** “ ” ‘ ’, or **Straight quotes** " '. Suggestions come back in your style, so a chapter never ends up with mixed quotes.

To convert text you already have, use **Quotes: Make curly / Make straight** at the bottom of the Edit tab for one chapter, or **whole book…** for every chapter. Each converted chapter comes back as a suggestion to review, like any other edit. Apostrophes (don't, 'em, the '90s, rock 'n' roll) and nested quotes are handled too.

## Themes

Click **Theme** at the top right to switch looks: **VS Code dark** (the default), **Warm dark**, **Light** and **The Forge**.

**The Forge** lights up the editor in ember orange, with a sugar-skull blacksmith keeping you company. While a pass runs, the smith hammers away and comments on the work ("Skimming the slag off the prose…", "Welding the scenes together…"), and finished edits come "fresh off the anvil." Buttons and layout stay exactly the same, and the animation turns off if your computer is set to reduce motion. Your choice is remembered.

## Your data

- Your projects, keys, settings and saved prompts live in **`~/Documents/Manuscript Editor Data`**, outside the app folder, so updating or reinstalling the app never touches your work.
- API keys are stored only on your computer, in `keys.json` in that folder. They never go into Git.
- To store the data somewhere else, set `MANUSCRIPT_EDITOR_DATA=/path/to/folder` before running `start.sh`.
- If you also use [Book & Royalty Tracker](https://github.com/miragoldwrites/book-and-royalty-tracker), it can copy the keys you set up here.

## Running it by hand (if the launchers don't suit you)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m uvicorn app.server:app --host 127.0.0.1 --port 8790
```

Then open http://localhost:8790.

## What's inside

```
app/server.py      the API
app/splitter.py    chapter detection
app/prompts.py     pass and steam prompts, heat levels, AI-ism list
app/intrusion.py   narrator-intrusion finder
app/grammar.py     question tags and misplaced modifiers
app/recommend.py   model suggestions
app/cloud.py       cloud providers (bring your own key)
app/local.py       local OpenAI-compatible servers, streaming
app/diffing.py     paragraph and word diffs
app/exporter.py    .docx / .md / .txt export
VERSION            this copy's version (the update banner compares it with GitHub)
desktop.py         the downloadable desktop app (opens the app in its own window)
packaging/         Windows installer script; .github/workflows builds the .dmg and installer
static/            the interface (plain HTML/CSS/JS, no build step)
examples/          a made-up sample manuscript
```

---

## Support

This app is free and provided **as-is**. Free support isn't offered. Read [SUPPORT.md](SUPPORT.md) before asking for help. Found a bug or have an idea? Open an issue using the **Bug report** or **Feature suggestion** form.

Paid setup help and custom work are coming. **[Join the waitlist](https://docs.google.com/forms/d/e/1FAIpQLSe0BeJKkPScyZjW1PbiUOdLPovWKEu0GcTd0Ocv1k4HovOaEQ/viewform)** to hear when they open.

## How it was built

Designed by **Mira Gold**, an author with 200+ published books and the founder of [Mira Gold's Writing Forge™](https://miragoldswritingforge.com), to edit her own manuscripts. The editing passes come from how she edits; the code was written with AI.

## License

[GNU AGPL-3.0](LICENSE). You're free to use, study, change and share it. If you distribute a changed version, or run one for other people over a network, you must share your changes under the same license.
