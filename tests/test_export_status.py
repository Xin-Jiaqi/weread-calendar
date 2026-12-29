"""Check the CLI result and the persisted status together without a login."""
import json
from pathlib import Path

import pytest

import weread_export_fixed_v13 as app


@pytest.mark.parametrize("failed_source,failed_books,allow_partial,status,exit_code", [
    (False, 0, False, "complete", 0),
    (True, 0, False, "partial", 1),
    (True, 0, True, "partial", 0),
    (False, 1, False, "partial", 1),
    (False, 1, True, "partial", 0),
    (False, 2, True, "failure", 1),
])
def test_export_exit_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                            failed_source: bool, failed_books: int,
                            allow_partial: bool, status: str, exit_code: int) -> None:
    books = [{"bookId": "a"}, {"bookId": "b"}]
    sources = [{"source": "shelf", "status": "ok"}]
    if failed_source:
        sources.append({"source": "notebook", "status": "error", "error": "timeout"})
    monkeypatch.setattr(app, "get_cookie_string", lambda *args: "synthetic")
    monkeypatch.setattr(app, "make_session", lambda *args: None)
    monkeypatch.setattr(app, "fetch_and_extract_books", lambda *a, **kw: (books, sources))
    monkeypatch.setattr(app, "fetch_book_readinfo", lambda *args: {})
    monkeypatch.setattr(app, "fetch_all_book_readinfo_parallel",
                        lambda **kw: ([], [], books[:failed_books], []))
    args = app.build_parser().parse_args([
        "--out-dir", str(tmp_path), "--no-report", "--export-png", "none",
        *(["--allow-partial"] if allow_partial else []),
    ])
    if exit_code:
        with pytest.raises(SystemExit) as exc:
            app.run(args)
        assert exc.value.code == exit_code
    else:
        app.run(args)
    manifest = json.loads((tmp_path / "weread_run_manifest.json").read_text())
    assert manifest["status"] == status
    assert manifest["counts"]["source_failures"] == int(failed_source)
    assert manifest["counts"]["failed_books"] == failed_books
