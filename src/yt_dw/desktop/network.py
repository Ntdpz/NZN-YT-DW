"""Check each remote WebEngine request, including thumbnail redirects."""
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor
from yt_dw.services import network


class PublicRequests(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.scheme() in ("file", "qrc", "data", "about"):
            return
        try:
            if url.scheme() != "https" or url.userName() or url.password():
                raise ValueError("HTTPS only")
            network.PUBLIC_POLICY.addresses(url.host(), url.port(443))
        except (OSError, ValueError):
            info.block(True)


def protect_profile(profile):
    interceptor = PublicRequests(profile)
    profile.setUrlRequestInterceptor(interceptor)
    profile.downloadRequested.connect(lambda request: request.cancel())
    return interceptor
