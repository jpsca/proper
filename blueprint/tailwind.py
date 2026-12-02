import sys

import pytailwindcss


def run(argv):
    if not argv:
        argv = ["--watch"]

    try:
      pytailwindcss.run(
        [
          "-i", "./assets/css/_input.css",
          "-o", "./assets/css/application.css",
          *argv
        ],
        auto_install=True,
        live_output=True,
        version="latest"
      )
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    run(sys.argv[1:])
