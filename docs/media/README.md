# At the proof desk

These are actual Chromium screenshots and a silent screen recording. Both books, illustrations and example prior reviews are authored for this project. The figures are rendered from the images extracted from the two EPUB files, not a reconstructed interface mockup.

**Text alternative for the film.** The desk opens on the float diagram: the resource name is unchanged, but the waterline differs. The reviewer opens the revised occurrence's source evidence, selects the unchanged datum disc and reads the earlier review note. They explicitly carry the prior alt-text review, mark the finding accepted, and filter to an ambiguous case whose candidates are not treated as matched pairs. Finally, the handoff dialog downloads these marks and restores the same downloaded JSON only after checking its edition and prior-register binding. The EPUBs are not edited.

## Re-record locally

```sh
python -m pip install playwright==1.65.2
python -m playwright install chromium
python tools/ui_media.py --out /path/to/new/media --ffmpeg ffmpeg
```

FFmpeg with libx264 and Playwright's recording helper are developer-only dependencies. Set `ATLAS_BROWSER_EXE` to use an existing Chrome installation. The script builds a report with `examples/prior-reviews.json`, then drives the actual offline interface. The package reuses the reviewed media; new recordings can vary with browser build, fonts and timing.
