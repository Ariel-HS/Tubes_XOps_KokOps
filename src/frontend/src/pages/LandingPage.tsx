import { Link } from "react-router-dom";
import {
  TrendingUp,
  Activity,
  Zap,
  ArrowRight,
  Brain,
  DollarSign,
  Clock,
} from "lucide-react";
import { InfoCard } from "@/components/InfoCard";
import { StepCard } from "@/components/StepCard";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-surface-950">
      <header className="fixed top-0 left-0 right-0 z-50 glass">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-8 h-8 text-primary-400" />
            <span className="text-xl font-bold text-white">KokOps</span>
          </div>
          <nav className="hidden md:flex items-center gap-8">
            <a
              href="#features"
              className="text-surface-300 hover:text-white transition-colors"
            >
              Features
            </a>
            <a
              href="#how-it-works"
              className="text-surface-300 hover:text-white transition-colors"
            >
              How It Works
            </a>
          </nav>
          <Link
            to="/dashboard"
            className="px-4 py-2 bg-primary-500 hover:bg-primary-600 text-white rounded-lg font-medium transition-colors flex items-center gap-2"
          >
            Open Dashboard
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </header>

      <section className="pt-32 pb-20 px-6">
        <div className="max-w-7xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary-500/10 border border-primary-500/20 text-primary-400 text-sm mb-8">
            <Zap className="w-4 h-4" />
            Real-time Crypto Predictions
          </div>
          <h1 className="text-5xl md:text-7xl font-bold text-white mb-6 leading-tight">
            ML-Powered
            <br />
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-primary-400 to-primary-600">
              Trading Signals
            </span>
          </h1>
          <p className="text-xl text-surface-400 max-w-2xl mx-auto mb-10">
            Get real-time Buy, Sell, or Hold signals for BTC-USD based on
            machine learning analysis of market trends and moving averages.
          </p>
          <Link
            to="/dashboard"
            className="inline-flex px-8 py-4 bg-primary-500 hover:bg-primary-600 text-white rounded-xl font-semibold text-lg transition-all hover:scale-105 items-center gap-2"
          >
            View Live Dashboard
            <ArrowRight className="w-5 h-5" />
          </Link>
        </div>
      </section>

      <section id="features" className="py-20 px-6 bg-surface-900/50">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-3xl md:text-4xl font-bold text-white text-center mb-16">
            Key Features
          </h2>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            <InfoCard
              icon={<Activity className="w-8 h-8" />}
              title="Live Market Data"
              description="Real-time BTC-USD price updates with 24-hour high, low, and change percentages"
            />
            <InfoCard
              icon={<Brain className="w-8 h-8" />}
              title="ML Predictions"
              description="Automated Buy/Sell/Hold signals based on moving average analysis"
            />
            <InfoCard
              icon={<Clock className="w-8 h-8" />}
              title="Auto-Refresh"
              description="Dashboard updates automatically every 30 seconds with latest data"
            />
          </div>
        </div>
      </section>

      <section id="how-it-works" className="py-20 px-6">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-3xl md:text-4xl font-bold text-white text-center mb-8">
            How It Works
          </h2>
          <p className="text-surface-400 text-center max-w-2xl mx-auto mb-16">
            Our system analyzes Bitcoin price movements with actual data and
            high accuracy.
          </p>
          <div className="grid md:grid-cols-3 gap-8">
            <StepCard
              step={1}
              title="Data Collection"
              description="We continuously collect real-time market data to analyze current price trends."
            />
            <StepCard
              step={2}
              title="Signal Analysis"
              description="Our ML model always using the latest data to make predictions."
            />
            <StepCard
              step={3}
              title="Actionable Signals"
              description="Receive clear Buy, Sell, or Hold recommendations with confidence levels."
            />
          </div>
        </div>
      </section>

      <section className="py-20 px-6 bg-surface-900/50">
        <div className="max-w-3xl mx-auto text-center">
          <DollarSign className="w-16 h-16 text-primary-400 mx-auto mb-6" />
          <h2 className="text-3xl md:text-4xl font-bold text-white mb-6">
            Ready to Start?
          </h2>
          <p className="text-xl text-surface-400 mb-8">
            Access real-time cryptocurrency prediction signals now.
          </p>
          <Link
            to="/dashboard"
            className="inline-flex px-8 py-4 bg-primary-500 hover:bg-primary-600 text-white rounded-xl font-semibold text-lg transition-all hover:scale-105 items-center gap-2"
          >
            Open Dashboard
            <ArrowRight className="w-5 h-5" />
          </Link>
        </div>
      </section>

      <footer className="py-8 px-6 border-t border-surface-800">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-6 h-6 text-primary-400" />
            <span className="font-semibold text-white">KokOps</span>
          </div>
          <p className="text-surface-500 text-sm">
            © 2024 KokOps. Cryptocurrency prediction dashboard.
          </p>
        </div>
      </footer>
    </div>
  );
}
