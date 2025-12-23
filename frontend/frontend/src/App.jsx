import { useMemo, useState } from "react";
import axios from "axios";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000";

function toNumber(x) {
  if (x === null || x === undefined) return null;
  const n = Number(x);
  return Number.isFinite(n) ? n : null;
}

function buildChartData(columns, rows) {
  if (!columns || columns.length < 2) return [];
  const xKey = columns[0];
  const yKey = columns[1];

  return rows
    .map((r) => ({
      [xKey]: r[0],
      [yKey]: toNumber(r[1]),
    }))
    .reverse(); // show time increasing left->right
}

export default function App() {
  const [query, setQuery] = useState("Show me daily revenue for last 30 days");
  const [limit, setLimit] = useState(30);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [resp, setResp] = useState(null);

  const chartData = useMemo(() => {
    if (!resp) return [];
    return buildChartData(resp.columns, resp.rows);
  }, [resp]);

  async function runQuery(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setResp(null);

    try {
      const r = await axios.post(`${API_BASE}/chat/query`, {
        query,
        limit: Number(limit),
      });
      setResp(r.data);
    } catch (err) {
      const msg =
        err?.response?.data?.detail ||
        err?.message ||
        "Request failed. Check backend is running.";
      setError(String(msg));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ maxWidth: 980, margin: "0 auto", padding: 20 }}>
      <h2>Trusted AI Analytics</h2>
      <p style={{ marginTop: 4, color: "#555" }}>
        Ask a question → backend maps to an approved KPI → returns chart-ready data.
      </p>

      <form onSubmit={runQuery} style={{ display: "flex", gap: 12, marginTop: 16 }}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g., Show me daily revenue for last 10 days"
          style={{
            flex: 1,
            padding: 10,
            borderRadius: 10,
            border: "1px solid #ddd",
          }}
        />
        <input
          type="number"
          value={limit}
          onChange={(e) => setLimit(e.target.value)}
          min={1}
          max={3650}
          style={{
            width: 110,
            padding: 10,
            borderRadius: 10,
            border: "1px solid #ddd",
          }}
        />
        <button
          type="submit"
          disabled={loading}
          style={{
            padding: "10px 14px",
            borderRadius: 10,
            border: "1px solid #ddd",
            cursor: loading ? "not-allowed" : "pointer",
          }}
        >
          {loading ? "Running..." : "Run"}
        </button>
      </form>

      <div style={{ display: "flex", gap: 10, marginTop: 12, flexWrap: "wrap" }}>
        <button
          onClick={() => setQuery("Show me daily revenue for last 30 days")}
          style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #eee" }}
        >
          Daily revenue
        </button>
        <button
          onClick={() => setQuery("Give monthly revenue, orders and aov")}
          style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #eee" }}
        >
          Monthly summary
        </button>
        <button
          onClick={() => setQuery("How are delivery times trending?")}
          style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #eee" }}
        >
          Delivery performance
        </button>
      </div>

      {error && (
        <div
          style={{
            marginTop: 14,
            padding: 12,
            borderRadius: 10,
            background: "#fff3f3",
            border: "1px solid #ffd1d1",
            color: "#a40000",
          }}
        >
          {error}
        </div>
      )}

      {resp && (
        <div style={{ marginTop: 18 }}>
          <div
            style={{
              padding: 14,
              border: "1px solid #eee",
              borderRadius: 14,
              background: "white",
            }}
          >
            <div style={{ fontWeight: 700 }}>{resp.metric_title}</div>
            <div style={{ marginTop: 6, color: "#555" }}>{resp.explanation}</div>

            {/* Chart (first two columns only) */}
            {resp.columns?.length >= 2 && (
              <div style={{ height: 320, marginTop: 16 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey={resp.columns[0]} />
                    <YAxis />
                    <Tooltip />
                    <Line type="monotone" dataKey={resp.columns[1]} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            {/* Table */}
            <div style={{ marginTop: 16, overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    {resp.columns.map((c) => (
                      <th
                        key={c}
                        style={{
                          textAlign: "left",
                          padding: 8,
                          borderBottom: "1px solid #eee",
                          fontSize: 13,
                        }}
                      >
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {resp.rows.map((r, idx) => (
                    <tr key={idx}>
                      {r.map((cell, j) => (
                        <td
                          key={j}
                          style={{
                            padding: 8,
                            borderBottom: "1px solid #f3f3f3",
                            fontSize: 13,
                            color: "#333",
                          }}
                        >
                          {cell ?? ""}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}