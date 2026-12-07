"""Template registry without importing manim (cheap for the CLI / local director)."""

CLASSES = {
    "equation_chain": "EquationChain", "function_plot": "FunctionPlot", "matrix_transform": "MatrixTransform",
    "neural_network": "NeuralNetwork", "attention": "AttentionHeatmap", "gradient_descent": "GradientDescent",
    "distribution": "Distribution", "sorting": "ArraySort", "graph_traversal": "GraphTraversal",
    "number_line": "NumberLineSteps", "counting_grid": "CountingGrid",
}
ALIASES = {"equation": "equation_chain", "equations": "equation_chain", "plot": "function_plot", "tangent": "function_plot",
           "area": "function_plot", "linear_transform": "matrix_transform", "matrix": "matrix_transform", "grid": "matrix_transform",
           "nn": "neural_network", "neural_net": "neural_network", "attention_heatmap": "attention", "heatmap": "attention",
           "gd": "gradient_descent", "probability": "distribution", "sampling": "distribution", "sort": "sorting",
           "array": "sorting", "bfs": "graph_traversal", "dfs": "graph_traversal", "tree": "graph_traversal",
           "graph": "graph_traversal", "induction": "number_line", "numberline": "number_line", "counting": "counting_grid",
           "combinatorics": "counting_grid", "grid_count": "counting_grid"}


def resolve(name):
    n = str(name).strip().lower().replace("-", "_").replace(" ", "_")
    n = ALIASES.get(n, n)
    return n if n in CLASSES else None
