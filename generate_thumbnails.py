"""Story -> the three horror thumbnails (owner's "STORY-WISE CINEMATIC HORROR THUMBNAIL GENERATION ENGINE", 15 Dec 2026).

    python generate_thumbnails.py <story.json | story.txt> [--youtube <bot thumbnail.jpg>] [--out work] [--id <story id>]

Uses the bot's own picture service (main.cf_request: the Cloudflare accounts in CF_ACCOUNT_ID / CF_API_TOKEN, the same
budget ledger) and the bot's typesetter. Without the Cloudflare keys it says exactly what is missing and makes no
pictures (no fake output). The daily run calls the same engine itself (main.platform_thumbnails)."""
import argparse
import json
import os
import sys


def load_story(path):
    txt = open(path, encoding="utf-8").read()
    try:
        st = json.loads(txt)
        if isinstance(st, dict):
            return st
    except ValueError:
        pass
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    return {"title": lines[0] if lines else "গল্প", "scenes": [{"place": "", "lines": [{"speaker": "narrator", "text": ln}
                                                                                     for ln in lines[1:]]}]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--youtube", default=None)
    ap.add_argument("--out", default="work")
    ap.add_argument("--id", default=None)
    a = ap.parse_args()
    story = load_story(a.story)
    title = str(story.get("title") or "গল্প")
    missing = [k for k in ("CF_ACCOUNT_ID", "CF_API_TOKEN") if not os.environ.get(k)]
    if missing and os.environ.get("MOCK") != "1":
        print("missing for the pictures:", ", ".join(missing), "- only the analysis and the reports are made")
        os.environ["PLATFORM_THUMBS_PICS"] = "0"
    if not os.environ.get("GEMINI_API_KEY"):
        print("note: GEMINI_API_KEY missing - the story analysis falls back to the writer's own notes")
    import main as M
    import platform_thumbs as PT

    def pic(prompt, out, w, h, seed, name):
        if os.environ.get("MOCK") == "1":
            return M.mock_image(out, seed)
        M.save_picture(M.cf_request(M.CF_MODEL, prompt, None, w, h, seed=seed), out)
        return True
    res = PT.run(story, title, "horror", a.out, a.id or os.path.splitext(os.path.basename(a.story))[0], pic,
                 youtube_path=a.youtube, log=print)
    print(json.dumps(res["report"], ensure_ascii=False, indent=1)[:4000])
    return 0 if res["report"]["made"] else 2


if __name__ == "__main__":
    sys.exit(main())
