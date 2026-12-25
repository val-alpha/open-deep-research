from pathlib import Path

DATASET_NAME = "input.csv"
FIGURES = ["figure_trend", "figure_histogram", "figure_bar", "figure_scatter"]
DATA_DIR = Path(__file__).resolve().parent.parent / 'data'
FIGURES_DIR = Path(__file__).resolve().parent

def main() -> None:
    from omniresearch.analysis import analyze_dataset
    from omniresearch.dataset import load_dataset
    from omniresearch.figures import make_dataset_figures
    dataset = load_dataset(DATA_DIR / DATASET_NAME)
    metrics = analyze_dataset(dataset)
    make_dataset_figures(dataset, metrics, FIGURES_DIR)

if __name__ == '__main__':
    main()
