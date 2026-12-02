import pytest

from .helpers import Project


# The tests compile the .jx files of the fixtures to modules next to them
collect_ignore_glob = ["fixtures/*"]


@pytest.fixture(params=[False, True], ids=["plain", "autoescape"])
def project(tmp_path, request) -> Project:
    """These tests run twice: without autoescape and with it."""
    return Project(tmp_path, autoescape=request.param)
