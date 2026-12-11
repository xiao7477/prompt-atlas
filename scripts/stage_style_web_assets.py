"""Copy the current public Style Prompts output into the Pages source snapshot."""

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory


WEB = Path(__file__).resolve().parents[1] / "web"


def main():
    output = WEB / "dist-public" / "library"
    destination = WEB / "pages-assets"
    with TemporaryDirectory(prefix=".style-pages-", dir=WEB) as temporary:
        staging = Path(temporary) / "new"
        library = staging / "library"
        library.mkdir(parents=True)
        shutil.copyfile(output / "styles.json", library / "styles.json")
        shutil.copytree(output / "styles", library / "styles")
        shutil.copytree(output / "thumbs", library / "thumbs")

        previous = Path(temporary) / "previous"
        if destination.exists():
            destination.rename(previous)
        try:
            staging.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise


if __name__ == "__main__":
    main()
