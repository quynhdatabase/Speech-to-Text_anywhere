"""Entry script that PyInstaller freezes into the VoiceType program."""
from voice_type.app import main


if __name__ == "__main__":
    raise SystemExit(main())
