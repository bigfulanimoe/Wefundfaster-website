import { Layout } from "@/components/Layout";
import { useState } from "react";
import { Link } from "wouter";
import { ArrowRight, Zap, Shield, Clock, ChevronDown, Mail, Phone, CheckCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { motion, AnimatePresence } from "framer-motion";
import { Helmet } from "react-helmet-async";

interface FAQItem {
  question: string;
  answer: string;
}

interface LoanPageProps {
  title: string;
  pageTitle: string;
  metaDescription: string;
  quickAnswer: string;
  description: string;
  image: string;
  features: { icon: any; title: string; text: string }[];
  requirements: string[];
  faqs: FAQItem[];
}

function FAQAccordion({ item, isOpen, onToggle }: { item: FAQItem; isOpen: boolean; onToggle: () => void }) {
  return (
    <div className="border-b border-gray-200 last:border-b-0">
      <button
        onClick={onToggle}
        className="w-full py-4 flex items-center justify-between text-left hover:bg-gray-50 transition-colors px-2 rounded-lg"
      >
        <span className="font-semibold text-[#0B1F3B] pr-4">{item.question}</span>
        <ChevronDown className={`w-5 h-5 text-[#1FAE5B] flex-shrink-0 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
      </button>
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <p className="px-2 pb-4 text-[#0B1F3B]/70 leading-relaxed">
              {item.answer}
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function LoanEducationPage({ title, pageTitle, metaDescription, quickAnswer, description, image, features, requirements, faqs }: LoanPageProps) {
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const canonicalUrl = `https://wefundfaster.com/${title.toLowerCase().replace(/\s+/g, '-').replace('&', 'and')}`;

  return (
    <Layout>
      <Helmet>
        <title>{pageTitle}</title>
        <meta name="description" content={metaDescription} />
        <link rel="canonical" href={canonicalUrl} />
        <meta name="robots" content="index,follow" />
        <meta property="og:title" content={pageTitle} />
        <meta property="og:description" content={metaDescription} />
        <meta property="og:url" content={canonicalUrl} />
        <meta property="og:type" content="website" />
        <meta property="og:site_name" content="WeFundFaster" />
        <meta name="twitter:card" content="summary_large_image" />
        <meta name="twitter:title" content={pageTitle} />
        <meta name="twitter:description" content={metaDescription} />
      </Helmet>
      <div className="flex-1 flex flex-col">
        {/* Hero Section */}
        <section className="bg-[#0B1F3B] text-white py-16 sm:py-24">
          <div className="max-w-7xl mx-auto px-4 grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
            <div className="space-y-6">
              <h1 className="text-4xl sm:text-6xl font-black tracking-tight leading-tight text-white">
                {title}
              </h1>
              <div className="bg-white/10 backdrop-blur rounded-2xl p-6 border border-white/20">
                <p className="text-lg text-white font-medium leading-relaxed">
                  {quickAnswer}
                </p>
              </div>
              <p className="text-xl text-white/80 leading-relaxed max-w-xl">
                {description}
              </p>
              <Button asChild size="lg" className="bg-[#1FAE5B] text-white font-bold text-lg px-8 rounded-2xl shadow-xl shadow-[#1FAE5B]/20">
                <a href="/#qualification" data-testid="btn-start-qualification-hero">Start Deal Qualification</a>
              </Button>
            </div>
            <div className="relative group">
              <div className="absolute inset-0 bg-[#1FAE5B]/20 blur-3xl rounded-full group-hover:bg-[#1FAE5B]/30 transition-all duration-500" />
              <img 
                src={image} 
                alt={title} 
                className="relative rounded-3xl shadow-2xl border border-white/10 w-full h-[400px] object-cover"
              />
            </div>
          </div>
        </section>

        {/* Overview Section */}
        <section className="py-20 bg-white">
          <div className="max-w-4xl mx-auto px-4 text-center">
            <span className="text-[#1FAE5B] font-bold tracking-widest uppercase text-sm mb-4 block">Overview</span>
            <h2 className="text-3xl sm:text-4xl font-black text-[#0B1F3B] mb-8">
              Why Choose {title}?
            </h2>
            <p className="text-lg text-[#0B1F3B]/70 leading-relaxed mb-16">
              Sometimes you need funds quickly, you're working on a property that doesn't meet traditional bank requirements, or you have less than perfect credit. Private lenders can offer a flexible solution tailored to the specific deal.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-8 text-left">
              {features.map((feature, i) => (
                <div key={i} className="p-8 rounded-3xl bg-[#F7F9FC] border border-gray-100 hover:border-[#1FAE5B]/30 transition-all duration-300">
                  <div className="h-12 w-12 rounded-2xl bg-[#1FAE5B]/10 flex items-center justify-center text-[#1FAE5B] mb-6">
                    <feature.icon className="w-6 h-6" />
                  </div>
                  <h4 className="text-xl font-bold text-[#0B1F3B] mb-3">{feature.title}</h4>
                  <p className="text-[#0B1F3B]/70 leading-relaxed">{feature.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Requirements Section */}
        <section className="py-16 bg-[#F7F9FC]">
          <div className="max-w-4xl mx-auto px-4">
            <h2 className="text-2xl sm:text-3xl font-bold text-[#0B1F3B] mb-8 text-center">
              Typical Requirements
            </h2>
            <div className="bg-white rounded-3xl p-8 shadow-sm border border-gray-100">
              <p className="text-sm text-[#0B1F3B]/60 mb-6 text-center">
                Requirements vary by lender. The following are commonly requested:
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {requirements.map((req, i) => (
                  <div key={i} className="flex items-start gap-3">
                    <CheckCircle className="w-5 h-5 text-[#1FAE5B] flex-shrink-0 mt-0.5" />
                    <span className="text-[#0B1F3B]/80">{req}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* FAQ Section */}
        <section className="py-16 bg-white">
          <div className="max-w-4xl mx-auto px-4">
            <h2 className="text-2xl sm:text-3xl font-bold text-[#0B1F3B] mb-8 text-center">
              Frequently Asked Questions
            </h2>
            <div className="bg-[#F7F9FC] rounded-3xl p-6">
              {faqs.map((faq, idx) => (
                <FAQAccordion
                  key={idx}
                  item={faq}
                  isOpen={openIndex === idx}
                  onToggle={() => setOpenIndex(openIndex === idx ? null : idx)}
                />
              ))}
            </div>
          </div>
        </section>

        {/* Contact Block */}
        <section className="py-12 bg-[#F7F9FC]">
          <div className="max-w-4xl mx-auto px-4">
            <div className="bg-white rounded-3xl p-8 shadow-sm border border-gray-100 text-center">
              <h3 className="text-xl font-bold text-[#0B1F3B] mb-4">Have Questions?</h3>
              <p className="text-[#0B1F3B]/60 mb-6">Reach out to our acquisitions team</p>
              <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
                <a 
                  href="mailto:acquisitions@wefundfaster.com"
                  className="flex items-center gap-2 px-6 py-3 rounded-xl bg-[#0B1F3B] text-white font-semibold transition-colors hover-elevate"
                  data-testid="link-email-contact"
                >
                  <Mail className="w-5 h-5" />
                  acquisitions@wefundfaster.com
                </a>
                <a 
                  href="tel:816-610-8175"
                  className="flex items-center gap-2 px-6 py-3 rounded-xl bg-[#1FAE5B] text-white font-semibold transition-colors hover-elevate"
                  data-testid="link-phone-contact"
                >
                  <Phone className="w-5 h-5" />
                  816-610-8175
                </a>
              </div>
            </div>
          </div>
        </section>

        {/* CTA Section */}
        <section className="py-20 bg-white">
          <div className="max-w-4xl mx-auto px-4">
            <div className="p-12 rounded-[40px] bg-[#0B1F3B] text-white text-center">
              <h3 className="text-3xl font-bold mb-6">Ready to see if your deal qualifies?</h3>
              <p className="text-white/70 mb-10 text-lg max-w-2xl mx-auto">
                Our simple 60-second intake process gets you in front of the right lenders instantly. No hard credit pulls to get started.
              </p>
              <Button asChild size="lg" className="bg-[#1FAE5B] text-white font-bold text-lg px-10 rounded-2xl">
                <a href="/#qualification" data-testid="btn-start-application-cta">Start Your Application <ArrowRight className="ml-2 w-5 h-5" /></a>
              </Button>
            </div>
          </div>
        </section>

        {/* FAQPage Schema */}
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify({
              "@context": "https://schema.org",
              "@type": "FAQPage",
              "mainEntity": faqs.map((faq) => ({
                "@type": "Question",
                "name": faq.question,
                "acceptedAnswer": {
                  "@type": "Answer",
                  "text": faq.answer
                }
              }))
            })
          }}
        />
      </div>
    </Layout>
  );
}

export function FixAndFlipPage() {
  return (
    <LoanEducationPage 
      title="Fix & Flip Loans"
      pageTitle="Fix-and-Flip Loans (Purchase + Rehab) | WeFundFaster"
      metaDescription="Explore fix-and-flip loans for real estate investors. Get funding for purchase and renovation with fast closing times and flexible terms."
      quickAnswer="Fix-and-flip loans are short-term financing designed for investors who purchase properties to renovate and resell. These loans typically cover both purchase price and rehab costs."
      description="Need funds fast to buy and renovate property for resale? Our private lending network delivers flexible, speed-oriented loans based on the deal - not just your credit. Get matched with lenders who understand flips, rehab budgets and fast timelines."
      image="https://images.unsplash.com/photo-1581094794329-c8112a89af12?auto=format&fit=crop&q=80&w=1200"
      features={[
        { icon: Zap, title: "Speed", text: "Private lenders can fund a deal in days or weeks instead of months." },
        { icon: Shield, title: "Flexibility", text: "There may be factors in a deal that would eliminate the possibility of a bank." },
        { icon: Clock, title: "Short Term", text: "Specifically designed for renovation projects with 6-18 month terms." }
      ]}
      requirements={[
        "Purchase contract or property address",
        "Detailed scope of work and rehab budget",
        "After-repair value (ARV) estimate",
        "Proof of funds for down payment",
        "Entity documents (LLC, if applicable)",
        "Bank statements showing reserves",
        "Prior flip experience (helpful but not always required)",
        "Exit strategy (sale or refinance plan)"
      ]}
      faqs={[
        { question: "What is a fix-and-flip loan?", answer: "A fix-and-flip loan is short-term financing designed for investors who purchase properties to renovate and resell for profit. These loans typically cover both the purchase price and renovation costs, with terms ranging from 6-18 months." },
        { question: "Do fix-and-flip loans cover rehab costs?", answer: "Yes, most fix-and-flip loans include funding for renovation costs. Lenders typically release rehab funds in draws as work is completed and inspected. The total loan amount is usually based on a percentage of the after-repair value (ARV)." },
        { question: "What's typically required to get approved for a fix-and-flip loan?", answer: "Common requirements include a detailed scope of work and budget, purchase contract, property appraisal (including ARV), proof of funds for down payment and reserves, and often some prior experience with renovation projects. Requirements vary by lender." },
        { question: "How fast can fix-and-flip loans close?", answer: "Many fix-and-flip lenders can close in 7-21 days, depending on the complexity of the deal and how quickly documentation is provided. Speed is one of the main advantages of private lending." },
        { question: "What is ARV and why does it matter?", answer: "ARV stands for After-Repair Value - the estimated value of the property after renovations are complete. Lenders use ARV to determine how much they'll lend, typically offering 70-80% of ARV including purchase and rehab costs." },
        { question: "Do I need experience to get a fix-and-flip loan?", answer: "Not always. While experience helps secure better terms, many lenders work with newer investors. You may need a larger down payment or pay slightly higher rates on your first few deals." },
        { question: "What happens if my renovation goes over budget?", answer: "Some lenders offer contingency reserves or allow budget modifications. It's important to build a buffer into your original budget and communicate proactively with your lender if costs change." },
        { question: "Can I use a fix-and-flip loan for a property I already own?", answer: "Yes, some lenders offer rehab-only loans for properties you already own. You can also refinance an existing property into a fix-and-flip loan if you need funds for renovations." }
      ]}
    />
  );
}

export function DSCRPage() {
  return (
    <LoanEducationPage 
      title="DSCR Rental Loans"
      pageTitle="DSCR Loans for Real Estate Investors | WeFundFaster"
      metaDescription="DSCR loans qualify based on property income, not personal income. No tax returns or W-2s required. Perfect for scaling your rental portfolio."
      quickAnswer="DSCR (Debt Service Coverage Ratio) loans qualify based on the property's rental income rather than your personal income. If the rent covers the mortgage, you may qualify regardless of your W-2 or tax returns."
      description="If your investment strategy involves short or long-term rentals then a DSCR loan can help. These loans are based on the property's income potential rather than debt-to-income ratios or personal income. Perfect for scaling your portfolio."
      image="https://images.unsplash.com/photo-1560518883-ce09059eeffa?auto=format&fit=crop&q=80&w=1200"
      features={[
        { icon: Zap, title: "No Income Verification", text: "No tax returns or W2s required. We focus on property cash flow." },
        { icon: Shield, title: "Entity Lending", text: "Close in your LLC name to protect your personal assets." },
        { icon: Clock, title: "Long Term", text: "30-year fixed rates available for stable cash-flowing rentals." }
      ]}
      requirements={[
        "Rental income documentation (lease or market rent analysis)",
        "Property appraisal",
        "Minimum DSCR ratio (typically 1.0 or higher)",
        "Entity documents (LLC preferred)",
        "Bank statements showing reserves",
        "Credit report (most lenders require 660+ score)",
        "Property insurance quote",
        "Title report"
      ]}
      faqs={[
        { question: "What is a DSCR loan?", answer: "A DSCR (Debt Service Coverage Ratio) loan is an investment property loan where qualification is based on the property's rental income rather than the borrower's personal income. If the property's income covers the debt payments, it may qualify regardless of your W-2 or tax returns." },
        { question: "What DSCR ratio do lenders typically look for?", answer: "Most lenders look for a DSCR of 1.0 or higher, meaning the property's rental income equals or exceeds the monthly mortgage payment. Some lenders may approve ratios as low as 0.75 with compensating factors like larger down payments or strong credit." },
        { question: "Do DSCR loans require personal income verification?", answer: "No, DSCR loans typically do not require personal income verification, tax returns, or W-2s. Qualification is based on the property's ability to generate sufficient rental income to cover the mortgage payment." },
        { question: "Can DSCR loans be used for short-term rentals (Airbnb)?", answer: "Yes, many DSCR lenders accept short-term rental income from platforms like Airbnb or VRBO. They may use actual booking history or projected income from comparable rentals in the area to calculate the DSCR." },
        { question: "What documents are commonly needed for DSCR underwriting?", answer: "Common documents include a rental agreement or lease, proof of rental income, property appraisal, title report, entity documents (if closing in an LLC), and bank statements showing reserves. Tax returns and pay stubs are typically not required." },
        { question: "Can I close in my LLC's name?", answer: "Yes, DSCR loans are commonly closed in an LLC or other business entity. This can provide liability protection and is often preferred by investors building larger portfolios." },
        { question: "What credit score do I need for a DSCR loan?", answer: "Most DSCR lenders require a minimum credit score of 620-680, though requirements vary. Higher credit scores typically qualify for better rates and terms." },
        { question: "Are DSCR loans available for multi-family properties?", answer: "Yes, DSCR loans are available for single-family homes, 2-4 unit properties, and in some cases larger multi-family properties. Each property type may have different requirements and terms." }
      ]}
    />
  );
}

export function BridgeLoansPage() {
  return (
    <LoanEducationPage 
      title="Bridge Loans"
      pageTitle="Bridge Loans for Real Estate Investors | WeFundFaster"
      metaDescription="Bridge loans provide fast, short-term financing to bridge the gap between acquisition and permanent financing. Close quickly on time-sensitive opportunities."
      quickAnswer="Bridge loans are short-term financing that 'bridges' the gap between acquiring a property and securing permanent financing. They're ideal when you need to close quickly or the property doesn't yet qualify for traditional loans."
      description="Need temporary financing to bridge the gap between acquisition and permanent financing? Our bridge loans provide the speed and flexibility required to move quickly on opportunistic deals."
      image="https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&q=80&w=1200"
      features={[
        { icon: Zap, title: "Rapid Closing", text: "Move as fast as cash with streamlined underwriting." },
        { icon: Shield, title: "Gap Funding", text: "Perfect for acquisitions, buyouts, or time-sensitive opportunities." },
        { icon: Clock, title: "Flexible Terms", text: "Interest-only payments with no prepayment penalties in most cases." }
      ]}
      requirements={[
        "Purchase contract or property documentation",
        "Clear exit strategy (refinance or sale plan)",
        "Property value documentation",
        "Entity documents (if applicable)",
        "Proof of funds for down payment",
        "Bank statements showing reserves",
        "Experience summary (helpful for larger deals)",
        "Timeline and project plan"
      ]}
      faqs={[
        { question: "What is a bridge loan in real estate?", answer: "A bridge loan is short-term financing that 'bridges' the gap between acquiring a property and securing permanent financing. It's commonly used when you need to close quickly on an opportunity or when the property doesn't yet qualify for traditional financing." },
        { question: "When should I use a bridge loan instead of a DSCR loan?", answer: "Use a bridge loan when you need to close faster than traditional financing allows, when the property needs significant work before it can generate rental income, or when you're transitioning between investment strategies. DSCR loans are better for stabilized, income-producing properties." },
        { question: "How fast can bridge loans close?", answer: "Bridge loans can often close in as little as 7-14 days, depending on the lender and property complexity. This speed makes them ideal for competitive markets or auction purchases where traditional financing timelines don't work." },
        { question: "What are typical bridge loan terms?", answer: "Bridge loans typically have terms of 6-24 months with interest-only payments. Rates are generally higher than permanent financing but offer flexibility and speed that traditional loans cannot match." },
        { question: "Do bridge loans require an exit strategy?", answer: "Yes, lenders want to see a clear plan for repaying the bridge loan, whether through refinancing into permanent financing, selling the property, or another exit. A solid exit strategy is crucial for approval." },
        { question: "Can I use a bridge loan for commercial property?", answer: "Yes, bridge loans are available for various property types including residential, multi-family, and commercial properties. Terms and requirements may vary based on property type and complexity." },
        { question: "What's the typical down payment for a bridge loan?", answer: "Bridge loans typically require 10-30% down, depending on the lender, property type, and borrower experience. Some lenders may require more for riskier deals or first-time borrowers." },
        { question: "Are there prepayment penalties on bridge loans?", answer: "Many bridge loans have no prepayment penalties or limited penalties, giving you flexibility to refinance or sell when the time is right. However, this varies by lender, so always confirm before closing." }
      ]}
    />
  );
}

export function RefinancePage() {
  return (
    <LoanEducationPage 
      title="Refinance Loans"
      pageTitle="Investment Property Refinance & Cash-Out | WeFundFaster"
      metaDescription="Refinance your investment property to lower rates or access equity. DSCR refinance options available - no income verification required."
      quickAnswer="Investment property refinancing lets you replace your current loan with better terms or access your property's equity through a cash-out refinance. DSCR refinance options are available without income verification."
      description="Unlock equity or lower your rate with our specialized refinance options for investment properties. Whether you're looking for a cash-out refinance to fund your next deal or rate-and-term to improve cash flow, we have you covered."
      image="https://images.unsplash.com/photo-1554469384-e58fac16e23a?auto=format&fit=crop&q=80&w=1200"
      features={[
        { icon: Zap, title: "Cash-Out Options", text: "Leverage your property's appreciation to pull out capital for new investments." },
        { icon: Shield, title: "Improved Cash Flow", text: "Reduce your monthly debt service and increase your portfolio's profitability." },
        { icon: Clock, title: "Fast Processing", text: "Streamlined appraisals and title work to get you funded quickly." }
      ]}
      requirements={[
        "Current mortgage statement",
        "Property appraisal",
        "Rental income documentation (lease or market analysis)",
        "Entity documents (if applicable)",
        "Bank statements showing reserves",
        "Property insurance",
        "Title report",
        "6-12 months of ownership history (for cash-out)"
      ]}
      faqs={[
        { question: "Can I refinance an investment property with DSCR?", answer: "Yes, DSCR loans are available for refinancing investment properties. You can use them for rate-and-term refinances to improve your interest rate or for cash-out refinances to access equity in your property for other investments." },
        { question: "What's the difference between rate-and-term refinance and cash-out refinance?", answer: "A rate-and-term refinance replaces your existing loan with a new one to get better terms (lower rate or different term) without taking out additional funds. A cash-out refinance lets you borrow more than you owe and receive the difference as cash." },
        { question: "What documents are needed for an investment property refinance?", answer: "Typical documents include proof of current rental income (leases, bank statements), property insurance, title information, current mortgage statement, property appraisal, and entity documents if refinancing in an LLC. DSCR refinances typically don't require income verification." },
        { question: "How soon can I refinance after purchasing?", answer: "Seasoning requirements vary by lender. Some allow refinancing immediately (no seasoning), while others require 3-12 months of ownership. Cash-out refinances typically have longer seasoning requirements than rate-and-term refinances." },
        { question: "What LTV can I get on a cash-out refinance?", answer: "Cash-out refinance LTVs typically range from 65-80% depending on the lender, property type, and your qualifications. Higher LTVs may be available with stronger credit scores and lower DSCR requirements." },
        { question: "Can I refinance multiple properties at once?", answer: "Yes, some lenders offer portfolio refinancing where you can consolidate multiple properties into a single loan or refinance several properties simultaneously. This can streamline the process and potentially improve terms." },
        { question: "Do I need to show income for a DSCR refinance?", answer: "No, DSCR refinances qualify based on the property's rental income covering the mortgage payment, not your personal income. This makes them ideal for self-employed investors or those with complex tax situations." },
        { question: "What if my current loan has a prepayment penalty?", answer: "Factor any prepayment penalty into your refinance analysis. In many cases, the savings from a lower rate or the value of accessing equity outweighs the penalty cost. Your lender can help you run the numbers." }
      ]}
    />
  );
}
