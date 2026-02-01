import { Layout } from "@/components/Layout";
import LeadFlow from "@/components/LeadFlow";
import DealQualificationForm from "@/components/DealQualificationForm";
import FundingAnswers from "@/components/FundingAnswers";
import { CheckCircle2 } from "lucide-react";
import { Link } from "wouter";

export default function Home() {
  return (
    <Layout>
      <div className="flex-1 flex flex-col items-center justify-center py-12 sm:py-20">
        <div className="w-full max-w-4xl mx-auto px-4">
          
          {/* Main Flow Component */}
          <div id="qualification" className="scroll-mt-24">
            <LeadFlow />
          </div>

          {/* Quick Links Section */}
          <div className="mt-12 grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Link href="/fix-and-flip" className="p-4 rounded-2xl bg-white border border-border hover:border-[#1FAE5B]/30 hover:shadow-md transition-all group">
              <h4 className="font-bold text-[#0B1F3B] group-hover:text-[#1FAE5B]">Fix & Flip Loans</h4>
              <p className="text-xs text-muted-foreground mt-1">Speed-oriented funding for renovations</p>
            </Link>
            <Link href="/dscr" className="p-4 rounded-2xl bg-white border border-border hover:border-[#1FAE5B]/30 hover:shadow-md transition-all group">
              <h4 className="font-bold text-[#0B1F3B] group-hover:text-[#1FAE5B]">DSCR Rental Loans</h4>
              <p className="text-xs text-muted-foreground mt-1">Asset-based long-term financing</p>
            </Link>
            <Link href="/bridge-loans" className="p-4 rounded-2xl bg-white border border-border hover:border-[#1FAE5B]/30 hover:shadow-md transition-all group">
              <h4 className="font-bold text-[#0B1F3B] group-hover:text-[#1FAE5B]">Bridge Loans</h4>
              <p className="text-xs text-muted-foreground mt-1">Gap funding for quick acquisitions</p>
            </Link>
            <Link href="/refinance" className="p-4 rounded-2xl bg-white border border-border hover:border-[#1FAE5B]/30 hover:shadow-md transition-all group">
              <h4 className="font-bold text-[#0B1F3B] group-hover:text-[#1FAE5B]">Refinance Loans</h4>
              <p className="text-xs text-muted-foreground mt-1">Unlock equity or lower your rates</p>
            </Link>
          </div>

          {/* Social Proof / Trust Indicators */}
          <div className="mt-16 pt-8 border-t border-border/50">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 text-center">
              <div className="flex flex-col items-center gap-2">
                <div className="h-10 w-10 rounded-full bg-green-100 flex items-center justify-center text-green-600 mb-1">
                  <CheckCircle2 className="w-6 h-6" />
                </div>
                <h4 className="font-bold text-primary">Fast Approval</h4>
                <p className="text-sm text-muted-foreground">Term sheets in 24 hours</p>
              </div>
              <div className="flex flex-col items-center gap-2">
                <div className="h-10 w-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 mb-1">
                  <CheckCircle2 className="w-6 h-6" />
                </div>
                <h4 className="font-bold text-primary">Competitive Rates</h4>
                <p className="text-sm text-muted-foreground">Rates starting at 6.5%</p>
              </div>
              <div className="flex flex-col items-center gap-2">
                <div className="h-10 w-10 rounded-full bg-purple-100 flex items-center justify-center text-purple-600 mb-1">
                  <CheckCircle2 className="w-6 h-6" />
                </div>
                <h4 className="font-bold text-primary">Simple Process</h4>
                <p className="text-sm text-muted-foreground">Minimal paperwork required</p>
              </div>
            </div>
          </div>

          {/* Deal Qualification Form */}
          <div className="mt-16 pt-8 border-t border-border/50">
            <DealQualificationForm />
          </div>

          {/* Funding Answers FAQ Section */}
          <div className="mt-16">
            <FundingAnswers />
          </div>
        </div>
      </div>
    </Layout>
  );
}
