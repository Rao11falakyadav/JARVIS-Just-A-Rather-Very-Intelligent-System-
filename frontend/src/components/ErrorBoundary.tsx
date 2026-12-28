import { AlertTriangle, RotateCcw } from "lucide-react";
import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  resetKey?: string;
  label?: string;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      message: error?.message || "Unexpected rendering error.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("JARVIS UI ErrorBoundary caught error:", error, info.componentStack);
  }

  componentDidUpdate(prevProps: Props): void {
    if (this.state.hasError && prevProps.resetKey !== this.props.resetKey) {
      this.setState({ hasError: false, message: "" });
    }
  }

  private handleReset = () => {
    this.setState({ hasError: false, message: "" });
  };

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="panel-surface hud-corners rounded-xl p-6 m-4 space-y-4 border border-rose-500/40 bg-rose-950/20">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
            <div className="space-y-1 min-w-0">
              <h2 className="text-sm font-semibold text-rose-200 tracking-wide">
                {this.props.label ? `${this.props.label} encountered a runtime error` : "JARVIS Console Error"}
              </h2>
              <p className="text-xs font-mono text-slate-300 break-words">{this.state.message}</p>
              <p className="text-[11px] text-slate-400">
                The rest of the console is safe. Retry this view or refresh the page after restarting the backend.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={this.handleReset}
              className="inline-flex items-center gap-1.5 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-3 py-1.5 text-xs"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Retry View
            </button>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-600 bg-navy-900 hover:border-cyan-500/45 text-slate-200 px-3 py-1.5 text-xs"
            >
              Reload App
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
