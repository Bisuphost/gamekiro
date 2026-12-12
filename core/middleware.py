import subprocess

from django.conf import settings
from django.http import HttpResponsePermanentRedirect


class WWWRedirectMiddleware:
    # https://www.<domain> and https://<domain> were both serving 200 with
    # identical content — a classic duplicate-host signal that splits
    # indexing/ranking signals in Search Console. SITE_URL, the sitemap, and
    # every canonical tag already use the bare apex domain, so this makes the
    # www host match that by redirecting it there instead.
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host()
        if host.startswith("www."):
            apex_host = host[len("www.") :]
            url = f"{request.scheme}://{apex_host}{request.get_full_path()}"
            return HttpResponsePermanentRedirect(url)
        return self.get_response(request)


class AutoBuildCSSMiddleware:
    # output.css is gitignored (it's a Tailwind build artifact) but tracked
    # on main for prod, so it vanishes from disk every time local dev
    # switches from main to a branch that doesn't track it. Dev-only: rebuild
    # it on request if it's missing or older than input.css, so that never
    # shows up as an unstyled page again.
    INPUT_CSS = settings.BASE_DIR / "static_src" / "input.css"
    OUTPUT_CSS = settings.BASE_DIR / "static" / "css" / "output.css"
    BUILD_SCRIPT = settings.BASE_DIR / "scripts" / "build-css.sh"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        self._rebuild_if_stale()
        return self.get_response(request)

    def _rebuild_if_stale(self):
        try:
            input_mtime = self.INPUT_CSS.stat().st_mtime
        except FileNotFoundError:
            return
        try:
            output_mtime = self.OUTPUT_CSS.stat().st_mtime
        except FileNotFoundError:
            output_mtime = 0
        if output_mtime < input_mtime:
            subprocess.run([str(self.BUILD_SCRIPT)], cwd=settings.BASE_DIR, check=False)
