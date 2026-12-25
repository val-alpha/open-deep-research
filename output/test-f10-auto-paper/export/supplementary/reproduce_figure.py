from pathlib import Path
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

values = [791.0, 478.0, 360.0, 177.0, 1899.0, 77.0, 7213.0, 1204.0, 5381.0, 2975.0, 11358.0, 10503.0, 3232.0, 10930.0, 14319.0, 52436.0, 7032.0, 3243.0, 2739.0, 326.0, 1266.0, 11370.0, 3938.0, 2474.0, 4552.0, 3238.0, 2336.0, 3690.0, 2377.0, 92.0, 203.0, 1832.0, 3689.0, 21140.0, 5117.0, 32751.0, 1277.0, 15093.0, 9642.0, 2355.0, 12088.0, 6571.0, 3095.0, 4438.0, 2085.0, 752.0, 3101.0, 4736.0, 3213.0]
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
