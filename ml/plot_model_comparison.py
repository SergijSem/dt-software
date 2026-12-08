from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


PROJECT_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = PROJECT_DIR / "reports" / "model_comparison.csv"
OUTPUT_FILE = PROJECT_DIR / "reports" / "model_comparison_metrics.png"


def main():
    df = pd.read_csv(INPUT_FILE)

    metrics = ["precision", "recall", "f1_score"]
    labels = ["Precision", "Recall", "F1-score"]

    ax = df.set_index("model")[metrics].T.plot(
        kind="bar",
        figsize=(10, 6),
        width=0.75
    )

    ax.set_title("Порівняння моделей виявлення аномалій")
    ax.set_xlabel("Метрика")
    ax.set_ylabel("Значення")
    ax.set_xticklabels(labels, rotation=0)
    ax.set_ylim(0, 1)
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.legend(title="Модель")

    plt.tight_layout()
    plt.savefig(OUTPUT_FILE, dpi=200)
    plt.close()

    print("ГРАФІК ПОБУДОВАНО")
    print(OUTPUT_FILE.relative_to(PROJECT_DIR))


if __name__ == "__main__":
    main()
