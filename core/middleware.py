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
