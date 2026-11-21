#include <iostream>
#include <queue>
#include <vector>

using Graph = std::vector<std::vector<int>>;

// 무방향 간선 추가
void add_edge(Graph& g, int u, int v) {
    g[u].push_back(v);
    g[v].push_back(u);
}

// BFS로 start에서 각 정점까지의 최단 간선 수. 도달할 수 없으면 -1.
std::vector<int> bfs_dist(const Graph& g, int start) {
    std::vector<int> dist(g.size(), -1);
    std::queue<int> q;
    dist[start] = 0;
    q.push(start);
    while (!q.empty()) {
        int u = q.front();
        q.pop();
        for (int v : g[u]) {
            if (dist[v] == -1) {      // 처음 방문할 때만 거리 확정
                dist[v] = dist[u] + 1;
                q.push(v);
            }
        }
    }
    return dist;
}

// 연결 요소 개수: 방문 안 한 정점마다 BFS를 한 번씩
int count_components(const Graph& g) {
    std::vector<bool> seen(g.size(), false);
    int comps = 0;
    for (int s = 0; s < (int)g.size(); s++) {
        if (seen[s]) continue;
        comps++;
        std::queue<int> q;
        q.push(s);
        seen[s] = true;
        while (!q.empty()) {
            int u = q.front();
            q.pop();
            for (int v : g[u]) if (!seen[v]) { seen[v] = true; q.push(v); }
        }
    }
    return comps;
}

int main() {
    Graph g(6);
    add_edge(g, 0, 1);
    add_edge(g, 1, 2);
    add_edge(g, 3, 4);
    for (int d : bfs_dist(g, 0)) std::cout << d << " ";
    std::cout << "\n" << count_components(g) << "\n";
}
