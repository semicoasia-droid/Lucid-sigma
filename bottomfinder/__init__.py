"""Lucid-sigma — 주식·코인 자동 저점 탐지 엔진."""


def _ascii_ca_bundle():
    """폴더 경로에 한글이 있으면 curl(야후 시세용 curl_cffi)이 인증서 파일을 못 읽어 시세가 비어 온다.
    → 인증서 파일을 영문 경로(임시 폴더)에 복사해 CURL_CA_BUNDLE 로 알려 준다. 서버(영문 경로)에서는 아무것도 안 함."""
    import os
    if os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE"):
        return
    try:
        import certifi
        src = certifi.where()
        if src.isascii():
            return
        import shutil
        import tempfile
        dst = os.path.join(tempfile.gettempdir(), "lucid_sigma_cacert.pem")
        if not dst.isascii():
            return
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
            shutil.copyfile(src, dst)
        os.environ["CURL_CA_BUNDLE"] = dst
    except Exception:  # noqa: BLE001
        pass


_ascii_ca_bundle()
