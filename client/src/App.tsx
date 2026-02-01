import { Switch, Route } from "wouter";
import { queryClient } from "./lib/queryClient";
import { QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { HelmetProvider } from "react-helmet-async";
import NotFound from "@/pages/not-found";
import Home from "@/pages/Home";
import DealIntake from "@/pages/DealIntake";
import { FixAndFlipPage, DSCRPage, BridgeLoansPage, RefinancePage } from "@/pages/Loans";

function Router() {
  return (
    <Switch>
      <Route path="/" component={Home} />
      <Route path="/deal-intake" component={DealIntake} />
      <Route path="/fix-and-flip" component={FixAndFlipPage} />
      <Route path="/dscr" component={DSCRPage} />
      <Route path="/bridge-loans" component={BridgeLoansPage} />
      <Route path="/refinance" component={RefinancePage} />
      <Route component={NotFound} />
    </Switch>
  );
}

function App() {
  return (
    <HelmetProvider>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider>
          <Toaster />
          <Router />
        </TooltipProvider>
      </QueryClientProvider>
    </HelmetProvider>
  );
}

export default App;
