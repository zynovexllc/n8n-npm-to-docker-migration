# Pictures and recordings

Which run made the files that are here now:

<!-- source:start -->
- `recording-unfixed.gif`, `recording-unfixed.webm`, `recording-new.gif`, `recording-new.webm`, `executions-unfixed.png`, `executions-new.png`: made on 2026-12-31 in containers by `bash demo.sh media`, commit f4c084a6afc0cb261a271027bfc99b26c36e270e
<!-- source:end -->

[scripts/update_readme.py](../../scripts/update_readme.py) writes these lines from `source.json`, where the capture records every file it
makes. A GitHub run with **commit_results** replaces the files and the lines together. `result.svg` appears only after such a run.
No picture or recording is edited by hand. The entries in `source.json` for the run without Docker were added by hand afterwards.

| File | Shows | Made by |
|---|---|---|
| `result.svg` | the result of every test; a drawing of measured results | [scripts/draw_result.py](../../scripts/draw_result.py) |
| `recording-unfixed.gif` | official tools only: the old data is there, a new request gets an error and is not saved. Short, for the README | [capture/capture.py](../../capture/capture.py) |
| `recording-unfixed.webm` | the same, full length | the same |
| `recording-new.gif` | repaired move: the same request succeeds and is saved. Short, for the README | the same |
| `recording-new.webm` | the same, full length | the same |
| `executions-unfixed.png` | n8n editor after the official tools only: the new call is missing from the list of executions | the same |
| `executions-new.png` | n8n editor after the repaired move: the same call is at the top of the list | the same |

## What is real and what is added

This describes recordings made by the present `capture.py`. Files marked "without Docker" above are older: no captions, and
pop-ups of n8n in some pictures.

- **The pictures are real.** A recording is a series of browser screenshots of n8n. Page loads and the moments between scenes are left out.
- **The page with the request is drawn by the script.** The request, the status and the answer on it are the real ones; a long answer
  is cut after 160 characters.
- **Added by [film.py](../../capture/film.py):** the caption line, and the coloured frames and labels. The GIFs also end each scene
  sooner. Nothing is edited by hand.
- **Captions are checked.** "All ... are there" appears only after every workflow, credential and execution id of the old system
  was found in the new n8n. The other captions need HTTP 500 and no new execution (`unfixed`), or HTTP 200 and exactly one new,
  successful execution (`new`).
- **No pop-ups.** n8n opens a "Production Checklist" over the list, and error messages in the corner. The script closes them, and checks
  before and after every picture that none is open.
- **Nothing covered.** After every picture the script hides whatever lies over a whole line of the list, the status or a node of the
  workflow, takes the picture again and compares the pixels. If one of them looks different, something covered it and the picture
  is refused. How the cover is drawn and which container it is in make no difference. Before filming, the script lays sheets drawn in
  different ways over each item in the real page. It has to notice every one, and must not mistake an empty sheet for a cover.
  Not checked: the lines between the nodes, their names, what an element draws over itself, and what something beside the item
  throws over it from outside its own box (such as an outer shadow). Not counted: covers smaller than about 10 pixels, very faint
  ones, and the outermost 4 pixels of an item.
- **GIF limits:** 20 seconds and 5 MB each.

If any of these checks fails, the capture fails and writes nothing.

GitHub Actions creates all of them on every push (artifact `media`). Starting the workflow by hand with
**commit_results** ticked puts everything here and into the README, provided every test passed. Locally:

```bash
bash demo.sh && bash demo.sh media
python3 scripts/draw_result.py && python3 scripts/update_readme.py
```
