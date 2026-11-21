import argparse
import logging

from app.generation import ensure_model_downloaded

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download a supported video model.")
    parser.add_argument("--model", default="wan-t2v-1.3b")
    args = parser.parse_args()
    path = ensure_model_downloaded(args.model)
    print(f"Model {args.model} is ready at {path}")


if __name__ == "__main__":
    main()
