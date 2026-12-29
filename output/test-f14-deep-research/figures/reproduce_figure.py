from pathlib import Path
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

values = [1.0, 2.0, 3.0]
output = Path(__file__).resolve().with_name("figure.svg")
figure = Figure(figsize=(6.4, 3.6))
FigureCanvasAgg(figure)
axis = figure.add_subplot(111)
axis.plot(range(1, len(values) + 1), values, marker='o')
axis.set_xlabel('Index')
axis.set_ylabel('Value')
axis.set_title('OmniResearch figure')
figure.tight_layout()
for suffix in ('.svg', '.pdf', '.png'):
    figure.savefig(output.with_suffix(suffix))
