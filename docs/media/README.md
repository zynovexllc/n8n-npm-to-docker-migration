# Pictures and recordings

They appear here only after a real run; until then this folder holds nothing but this page. Nothing here is edited by hand.

| File | Shows | Made by |
|---|---|---|
| `result.svg` | the result of every test; a drawing of measured results | [scripts/draw_result.py](../../scripts/draw_result.py) |
| `executions-unfixed.png` | n8n editor after the official tools only: a new call is missing from the list of executions | [capture/capture.py](../../capture/capture.py) |
| `executions-new.png` | n8n editor after the repaired move: the same call is in the list | the same |
| `recording-unfixed.webm`, `recording-new.webm` | the list, the call with its real answer, the list again | the same |

The capture keeps its files only if n8n answered with HTTP 500 and stored nothing (`unfixed`), or answered with HTTP 200 and
stored one execution (`new`).

GitHub Actions creates the screenshots and recordings on every push (artifact `media`). Starting the workflow by hand with
**commit_results** ticked puts everything here and into the README, provided every test passed. Locally:

```bash
bash demo.sh && bash demo.sh media
python3 scripts/draw_result.py && python3 scripts/update_readme.py
```
