# Example

[`full-stack-fastapi-template-explainer.mp4`](full-stack-fastapi-template-explainer.mp4)
is a 90-second, 1920x1080, captions-only video of
[fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)
at commit `f8c6c14`. It includes all eight sections, the two optional ones among them.

It was rendered from
[`full-stack-fastapi-template-storyboard.json`](full-stack-fastapi-template-storyboard.json):

```bash
python scripts/analyze_repo.py full-stack-fastapi-template -o out/analysis.json
python scripts/validate_storyboard.py examples/full-stack-fastapi-template-storyboard.json --repo full-stack-fastapi-template
python scripts/render.py examples/full-stack-fastapi-template-storyboard.json --repo full-stack-fastapi-template
```
