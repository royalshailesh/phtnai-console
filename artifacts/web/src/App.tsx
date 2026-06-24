import { Switch, Route, Router as WouterRouter, useLocation } from "wouter";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect } from "react";
import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AuthProvider, useAuth } from "@/hooks/use-auth";
import { AppShell } from "@/components/AppShell";
import HubPage from "@/pages/hub";
import LoginPage from "@/pages/login";
import WorkflowPage from "@/pages/products";
import RunsPage from "@/pages/runs";
import SettingsPage from "@/pages/settings";
import NotFound from "@/pages/not-found";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      refetchOnMount: false,
    },
  },
});

function Protected({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const [location, navigate] = useLocation();

  useEffect(() => {
    if (!loading && !user) navigate(`/login?from=${encodeURIComponent(location)}`);
  }, [loading, user, navigate, location]);

  if (loading || !user) {
    return (
      <div style={{
        minHeight: "100vh", background: "#0A0A0A",
        display: "flex", alignItems: "center", justifyContent: "center",
      }}>
        <div style={{
          width: "28px", height: "28px", borderRadius: "50%",
          border: "2px solid #222", borderTopColor: "#E0B47C",
          animation: "spin 0.75s linear infinite",
        }} />
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    );
  }
  return <AppShell>{children}</AppShell>;
}

function ProtectedBare({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const [location, navigate] = useLocation();

  useEffect(() => {
    if (!loading && !user) navigate(`/login?from=${encodeURIComponent(location)}`);
  }, [loading, user, navigate, location]);

  if (loading || !user) {
    return (
      <div style={{
        minHeight: "100vh", background: "#0A0A0A",
        display: "flex", alignItems: "center", justifyContent: "center",
      }}>
        <div style={{
          width: "28px", height: "28px", borderRadius: "50%",
          border: "2px solid #222", borderTopColor: "#E0B47C",
          animation: "spin 0.75s linear infinite",
        }} />
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    );
  }
  return <>{children}</>;
}

function Router() {
  return (
    <Switch>
      <Route path="/login" component={LoginPage} />
      <Route path="/" component={HubPage} />
      <Route path="/runs" component={() => <Protected><RunsPage /></Protected>} />
      <Route path="/settings" component={() => <Protected><SettingsPage /></Protected>} />
      <Route path="/run/:product" component={() => <Protected><WorkflowPage /></Protected>} />
      <Route path="/run/:product/:runId" component={() => <Protected><WorkflowPage /></Protected>} />
      <Route component={NotFound} />
    </Switch>
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <AuthProvider>
          <WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/, "")}>
            <Router />
          </WouterRouter>
          <Toaster />
        </AuthProvider>
      </TooltipProvider>
    </QueryClientProvider>
  );
}

export default App;
