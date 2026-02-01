import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

interface FAQItem {
  question: string;
  answer: string;
  category: string;
}

const faqs: FAQItem[] = [
  {
    category: "DSCR Loans",
    question: "What is a DSCR loan?",
    answer: "A DSCR (Debt Service Coverage Ratio) loan is an investment property loan where qualification is based on the property's rental income rather than the borrower's personal income. If the property's income covers the debt payments, it may qualify regardless of your W-2 or tax returns."
  },
  {
    category: "DSCR Loans",
    question: "What DSCR ratio do lenders typically look for?",
    answer: "Most lenders look for a DSCR of 1.0 or higher, meaning the property's rental income equals or exceeds the monthly mortgage payment. Some lenders may approve ratios as low as 0.75 with compensating factors like larger down payments or strong credit."
  },
  {
    category: "DSCR Loans",
    question: "Do DSCR loans require personal income verification?",
    answer: "No, DSCR loans typically do not require personal income verification, tax returns, or W-2s. Qualification is based on the property's ability to generate sufficient rental income to cover the mortgage payment."
  },
  {
    category: "DSCR Loans",
    question: "Can DSCR loans be used for short-term rentals (Airbnb)?",
    answer: "Yes, many DSCR lenders accept short-term rental income from platforms like Airbnb or VRBO. They may use actual booking history or projected income from comparable rentals in the area to calculate the DSCR."
  },
  {
    category: "DSCR Loans",
    question: "What documents are commonly needed for DSCR underwriting?",
    answer: "Common documents include a rental agreement or lease, proof of rental income, property appraisal, title report, entity documents (if closing in an LLC), and bank statements showing reserves. Tax returns and pay stubs are typically not required."
  },
  {
    category: "Bridge Loans",
    question: "What is a bridge loan in real estate?",
    answer: "A bridge loan is short-term financing that 'bridges' the gap between acquiring a property and securing permanent financing. It's commonly used when you need to close quickly on an opportunity or when the property doesn't yet qualify for traditional financing."
  },
  {
    category: "Bridge Loans",
    question: "When should I use a bridge loan instead of a DSCR loan?",
    answer: "Use a bridge loan when you need to close faster than traditional financing allows, when the property needs significant work before it can generate rental income, or when you're transitioning between investment strategies. DSCR loans are better for stabilized, income-producing properties."
  },
  {
    category: "Bridge Loans",
    question: "How fast can bridge loans close?",
    answer: "Bridge loans can often close in as little as 7-14 days, depending on the lender and property complexity. This speed makes them ideal for competitive markets or auction purchases where traditional financing timelines don't work."
  },
  {
    category: "Fix & Flip Loans",
    question: "What is a fix-and-flip loan?",
    answer: "A fix-and-flip loan is short-term financing designed for investors who purchase properties to renovate and resell for profit. These loans typically cover both the purchase price and renovation costs, with terms ranging from 6-18 months."
  },
  {
    category: "Fix & Flip Loans",
    question: "Do fix-and-flip loans cover rehab costs?",
    answer: "Yes, most fix-and-flip loans include funding for renovation costs. Lenders typically release rehab funds in draws as work is completed and inspected. The total loan amount is usually based on a percentage of the after-repair value (ARV)."
  },
  {
    category: "Fix & Flip Loans",
    question: "What's typically required to get approved for a fix-and-flip loan?",
    answer: "Common requirements include a detailed scope of work and budget, purchase contract, property appraisal (including ARV), proof of funds for down payment and reserves, and often some prior experience with renovation projects. Requirements vary by lender."
  },
  {
    category: "Refinance Loans",
    question: "Can I refinance an investment property with DSCR?",
    answer: "Yes, DSCR loans are available for refinancing investment properties. You can use them for rate-and-term refinances to improve your interest rate or for cash-out refinances to access equity in your property for other investments."
  },
  {
    category: "Refinance Loans",
    question: "What's the difference between rate-and-term refinance and cash-out refinance?",
    answer: "A rate-and-term refinance replaces your existing loan with a new one to get better terms (lower rate or different term) without taking out additional funds. A cash-out refinance lets you borrow more than you owe and receive the difference as cash."
  },
  {
    category: "Refinance Loans",
    question: "What documents are needed for an investment property refinance?",
    answer: "Typical documents include proof of current rental income (leases, bank statements), property insurance, title information, current mortgage statement, property appraisal, and entity documents if refinancing in an LLC. DSCR refinances typically don't require income verification."
  }
];

function FAQAccordion({ item, isOpen, onToggle }: { item: FAQItem; isOpen: boolean; onToggle: () => void }) {
  return (
    <div className="border-b border-gray-200 last:border-b-0">
      <button
        onClick={onToggle}
        className="w-full py-4 flex items-center justify-between text-left hover:bg-gray-50 transition-colors px-2 rounded-lg"
        data-testid={`faq-toggle-${item.question.slice(0, 20).replace(/\s+/g, '-').toLowerCase()}`}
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

export default function FundingAnswers() {
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  const categories = ["DSCR Loans", "Bridge Loans", "Fix & Flip Loans", "Refinance Loans"];

  return (
    <section className="py-16 bg-white rounded-3xl shadow-sm border border-gray-100">
      <div className="max-w-4xl mx-auto px-6">
        <div className="text-center mb-12">
          <h2 className="text-3xl sm:text-4xl font-bold text-[#0B1F3B] mb-4">
            Funding Answers
          </h2>
          <p className="text-lg text-[#0B1F3B]/60 max-w-2xl mx-auto">
            Quick answers to common questions about investment property financing
          </p>
        </div>

        <div className="space-y-8">
          {categories.map((category) => (
            <div key={category}>
              <h3 className="text-lg font-bold text-[#1FAE5B] mb-4 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#1FAE5B]"></span>
                {category}
              </h3>
              <div className="bg-[#F7F9FC] rounded-2xl p-4">
                {faqs
                  .filter((faq) => faq.category === category)
                  .map((faq, idx) => {
                    const globalIndex = faqs.findIndex(f => f.question === faq.question);
                    return (
                      <FAQAccordion
                        key={faq.question}
                        item={faq}
                        isOpen={openIndex === globalIndex}
                        onToggle={() => setOpenIndex(openIndex === globalIndex ? null : globalIndex)}
                      />
                    );
                  })}
              </div>
            </div>
          ))}
        </div>
      </div>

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
    </section>
  );
}

export { faqs };
