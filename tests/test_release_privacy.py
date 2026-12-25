from pathlib import Path
from runpy import run_path

inspect_file = run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/check-release-privacy.py")
)["inspect_file"]


def test_privacy_scan_flags_sensitive_content_without_echoing_values() -> None:
    private_path = (
        b"C:"
        + bytes([92])
        + b"Users"
        + bytes([92])
        + b"operator"
        + bytes([92])
        + b"file"
    )
    email = b"operator" + b"@" + b"personal.testmail"
    assert set(inspect_file(Path("notes.txt"), private_path + b" " + email)) == {
        "private-windows-path",
        "email",
    }
    assert inspect_file(Path("notes.txt"), b"release@veriforge.invalid") == []
    assert "private-posix-path" in inspect_file(
        Path("notes.txt"), b"/" + b"home/" + b"operator/file"
    )
    assert inspect_file(Path("var/state.sqlite"), b"\0") == [
        "temporary-or-sensitive-file"
    ]
    assert inspect_file(Path("backend/.env"), b"") == ["temporary-or-sensitive-file"]
