import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  TrendingUp,
  TrendingDown,
  Minus,
  RefreshCw,
  ArrowLeft,
  Activity,
  Clock,
  BarChart3,
  Settings,
  ChevronDown,
} from "lucide-react";
import { api, type PredictionResponse } from "@/lib/api";
import { MetricCard } from "@/components/MetricCard";

const AVAILABLE_PRODUCTS = [
  { id: "BTC-USD", name: "Bitcoin", symbol: "BTC" },
  { id: "ETH-USD", name: "Ethereum", symbol: "ETH" },
  { id: "SOL-USD", name: "Solana", symbol: "SOL" },
  { id: "DOGE-USD", name: "Dogecoin", symbol: "DOGE" },
  { id: "XRP-USD", name: "Ripple", symbol: "XRP" },
];

const SUPERSET_URL =
  window.ENV?.VITE_SUPERSET_URL ||
  import.meta.env.VITE_SUPERSET_URL ||
  "http://localhost:8088";
const SUPERSET_DASHBOARD_ID =
  window.ENV?.VITE_SUPERSET_DASHBOARD_ID ||
  import.meta.env.VITE_SUPERSET_DASHBOARD_ID ||
  "";

export default function DashboardPage() {
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showSuperset, setShowSuperset] = useState(true);
  const [selectedProduct, setSelectedProduct] = useState(
    AVAILABLE_PRODUCTS[0].id
  );
  const [showProductDropdown, setShowProductDropdown] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const predictionData = await api.getPrediction(selectedProduct);
      setPrediction(predictionData);
    } catch (err) {
      setError(
        `Failed to fetch prediction for ${selectedProduct}. Inference service may be offline.`
      );
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, [selectedProduct]);

  const signalConfig = {
    BUY: {
      icon: TrendingUp,
      color: "text-green-400",
      bg: "bg-green-500/10",
      border: "border-green-500/30",
    },
    SELL: {
      icon: TrendingDown,
      color: "text-red-400",
      bg: "bg-red-500/10",
      border: "border-red-500/30",
    },
    HOLD: {
      icon: Minus,
      color: "text-yellow-400",
      bg: "bg-yellow-500/10",
      border: "border-yellow-500/30",
    },
  };

  const currentSignal = prediction?.signal || "HOLD";
  const config = signalConfig[currentSignal as keyof typeof signalConfig];
  const SignalIcon = config.icon;

  return (
    <div className="min-h-screen bg-gray-950">
      <header className="bg-gray-900/80 backdrop-blur-lg border-b border-gray-800 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Link
              to="/"
              className="p-2 hover:bg-gray-800 rounded-lg transition-colors"
            >
              <ArrowLeft className="w-5 h-5 text-gray-400" />
            </Link>
            <div className="flex items-center gap-2">
              <TrendingUp className="w-7 h-7 text-blue-400" />
              <span className="text-lg font-bold text-white">
                KokOps Dashboard
              </span>
            </div>
          </div>
          <div className="flex items-center gap-4">
            {/* Product Selector */}
            <div className="relative">
              <button
                onClick={() => setShowProductDropdown(!showProductDropdown)}
                className="flex items-center gap-2 px-4 py-2 bg-gray-800 hover:bg-gray-700 rounded-lg transition-colors border border-gray-700"
              >
                <span className="text-white font-medium">
                  {AVAILABLE_PRODUCTS.find((p) => p.id === selectedProduct)
                    ?.symbol || "BTC"}
                </span>
                <ChevronDown
                  className={`w-4 h-4 text-gray-400 transition-transform ${
                    showProductDropdown ? "rotate-180" : ""
                  }`}
                />
              </button>
              {showProductDropdown && (
                <div className="absolute right-0 mt-2 w-48 bg-gray-800 border border-gray-700 rounded-lg shadow-xl z-50">
                  {AVAILABLE_PRODUCTS.map((product) => (
                    <button
                      key={product.id}
                      onClick={() => {
                        setSelectedProduct(product.id);
                        setShowProductDropdown(false);
                      }}
                      className={`w-full text-left px-4 py-3 hover:bg-gray-700 transition-colors first:rounded-t-lg last:rounded-b-lg ${
                        selectedProduct === product.id
                          ? "bg-blue-600/20 text-blue-400"
                          : "text-white"
                      }`}
                    >
                      <span className="font-medium">{product.symbol}</span>
                      <span className="text-gray-400 text-sm ml-2">
                        {product.name}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="flex items-center gap-2 text-gray-400 text-sm">
              <Activity
                className={`w-4 h-4 ${
                  loading ? "animate-pulse text-yellow-400" : "text-green-400"
                }`}
              />
              <span>{loading ? "Updating" : "Live"}</span>
            </div>
            <button
              onClick={fetchData}
              disabled={loading}
              className="p-2 hover:bg-gray-800 rounded-lg transition-colors disabled:opacity-50"
            >
              <RefreshCw
                className={`w-5 h-5 text-gray-400 ${
                  loading ? "animate-spin" : ""
                }`}
              />
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        {error && (
          <div className="mb-6 p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400">
            {error}
          </div>
        )}

        {/* Signal Card */}
        <div className="mb-8">
          <div
            className={`p-8 rounded-2xl ${config.bg} border ${config.border}`}
          >
            <div className="flex flex-col md:flex-row items-center justify-between gap-6">
              <div className="flex items-center gap-6">
                <div
                  className={`w-20 h-20 rounded-2xl ${config.bg} flex items-center justify-center`}
                >
                  <SignalIcon className={`w-10 h-10 ${config.color}`} />
                </div>
                <div>
                  <p className="text-gray-400 text-sm mb-1">Current Signal</p>
                  <h2 className={`text-4xl font-bold ${config.color}`}>
                    {currentSignal}
                  </h2>
                </div>
              </div>
              <div className="text-center md:text-right">
                <p className="text-gray-400 text-sm mb-1">
                  {prediction?.product_id || "BTC-USD"} Price
                </p>
                <p className="text-3xl font-bold text-white font-mono">
                  $
                  {(prediction?.price || 0).toLocaleString("en-US", {
                    minimumFractionDigits: 2,
                  })}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Metrics Grid */}
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <MetricCard
            label="Confidence"
            value={`${((prediction?.confidence || 0) * 100).toFixed(1)}%`}
          />
          <MetricCard
            label="SMA (Short)"
            value={`$${(prediction?.sma_short || 0).toLocaleString("en-US", {
              minimumFractionDigits: 2,
            })}`}
          />
          <MetricCard
            label="SMA (Long)"
            value={`$${(prediction?.sma_long || 0).toLocaleString("en-US", {
              minimumFractionDigits: 2,
            })}`}
          />
          <MetricCard
            label="Last Updated"
            value={
              prediction?.timestamp
                ? new Date(prediction.timestamp).toLocaleTimeString()
                : "--:--:--"
            }
            icon={<Clock className="w-4 h-4" />}
          />
        </div>

        {/* Model Info */}
        <div className="p-6 rounded-2xl bg-gray-900/50 border border-gray-800 mb-8">
          <div className="flex items-center gap-2 mb-4">
            <Settings className="w-5 h-5 text-gray-400" />
            <h3 className="text-lg font-semibold text-white">
              Model Information
            </h3>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            <div>
              <p className="text-gray-400 text-sm">Model Version</p>
              <p className="text-xl font-mono text-white">
                {prediction?.model_version || "N/A"}
              </p>
            </div>
            <div>
              <p className="text-gray-400 text-sm">Candles Analyzed</p>
              <p className="text-xl font-mono text-white">
                {prediction?.candle_count || 0}
              </p>
            </div>
            <div>
              <p className="text-gray-400 text-sm">Strategy</p>
              <p className="text-xl font-mono text-white">SMA Crossover</p>
            </div>
          </div>
        </div>

        {/* Superset Chart Embed */}
        <div className="p-6 rounded-2xl bg-gray-900/50 border border-gray-800">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-gray-400" />
              <h3 className="text-lg font-semibold text-white">OHLC Chart</h3>
            </div>
            <button
              onClick={() => setShowSuperset(!showSuperset)}
              className="text-sm text-gray-400 hover:text-white transition-colors"
            >
              {showSuperset ? "Hide" : "Show"}
            </button>
          </div>

          {showSuperset ? (
            SUPERSET_DASHBOARD_ID ? (
              <iframe
                src={`${SUPERSET_URL}/superset/dashboard/${SUPERSET_DASHBOARD_ID}/?standalone=1`}
                className="w-full h-96 rounded-lg border border-gray-700"
                title="OHLC Chart"
              />
            ) : (
              <div className="h-64 flex flex-col items-center justify-center text-gray-500 bg-gray-900 rounded-lg">
                <BarChart3 className="w-12 h-12 mb-4 text-gray-600" />
                <p className="text-lg font-medium mb-2">
                  Superset Dashboard Not Configured
                </p>
                <p className="text-sm text-center max-w-md">
                  Set{" "}
                  <code className="bg-gray-800 px-2 py-1 rounded">
                    VITE_SUPERSET_DASHBOARD_ID
                  </code>{" "}
                  in your environment after creating a dashboard in Superset.
                </p>
                <a
                  href={SUPERSET_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-4 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors"
                >
                  Open Superset
                </a>
              </div>
            )
          ) : (
            <div className="h-16 flex items-center justify-center text-gray-500">
              Chart hidden
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
