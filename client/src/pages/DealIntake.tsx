import { Layout } from "@/components/Layout";
import { Hammer, Clock } from "lucide-react";
import { Link } from "wouter";

export default function DealIntake() {
  return (
    <Layout>
      <div className="flex-1 flex flex-col items-center justify-center p-8 text-center min-h-[60vh]">
        <div className="max-w-md w-full bg-white rounded-3xl p-8 shadow-xl shadow-primary/5 border border-border">
          <div className="w-20 h-20 bg-primary/5 rounded-full flex items-center justify-center mx-auto mb-6 text-primary">
            <Hammer className="w-10 h-10" />
          </div>
          
          <h1 className="text-2xl md:text-3xl font-bold text-primary mb-4 font-display">
            Under Construction
          </h1>
          
          <p className="text-muted-foreground mb-8 text-lg">
            The full deal intake form is currently being built. Your initial interest has been recorded!
          </p>

          <div className="space-y-4">
            <div className="flex items-center justify-center gap-2 text-sm text-secondary font-medium bg-secondary/10 py-3 rounded-xl">
              <Clock className="w-4 h-4" />
              <span>We'll reach out shortly</span>
            </div>

            <Link href="/" className="block w-full py-4 rounded-xl bg-primary text-white font-bold shadow-lg hover:shadow-xl hover:bg-primary/90 transition-all active:scale-[0.98]">
              Return Home
            </Link>
          </div>
        </div>
      </div>
    </Layout>
  );
}
