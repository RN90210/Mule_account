import networkx as nx
import matplotlib.pyplot as plt
from create_graph import create_graph

def visualize_graph(file_path):
    data = create_graph(file_path, sample_size=5000)

    G = nx.DiGraph()

    edge_index = data["account", "transfers", "account"].edge_index

    edges = edge_index.numpy().T

    for u, v in edges:
        G.add_edge(u, v)

    plt.figure(figsize=(10, 8))
    nx.draw(G, node_size=20, edge_color="gray", with_labels=False)
    plt.title("Transaction Graph (Sample)")
    plt.show()


if __name__ == "__main__":
    visualize_graph(r"/Users/samarth/Desktop/AML/Mule_account/data/joined_data.csv")