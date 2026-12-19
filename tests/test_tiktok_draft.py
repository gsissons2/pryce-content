import importlib
import os


def load(mode):
    os.environ["ZERNIO_TIKTOK_DRAFT"] = mode
    from publish import zernio
    return importlib.reload(zernio)


def test_photos_mode_drafts_only_photo_posts():
    z = load("photos")
    assert z.tiktok_draft("carousel") is True
    assert z.tiktok_draft("video") is False


def test_true_and_false_modes():
    assert load("true").tiktok_draft("video") is True
    z = load("false")
    assert z.tiktok_draft("carousel") is False and z.tiktok_draft("video") is False
    os.environ.pop("ZERNIO_TIKTOK_DRAFT")
    importlib.reload(z)
