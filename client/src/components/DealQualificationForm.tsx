import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Home, Building, Building2, Store, Send, CheckCircle, Loader2 } from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import { apiRequest } from "@/lib/queryClient";

type PropertyType = "Single-Family" | "2-4 Units" | "Multifamily" | "Commercial";
type FundingType = "Purchase" | "Refinance" | "Bridge" | "Equity";
type Timeline = "ASAP" | "30 days" | "60 days" | "Flexible";

const propertyOptions: { id: PropertyType; label: string; icon: typeof Home }[] = [
  { id: "Single-Family", label: "Single-Family", icon: Home },
  { id: "2-4 Units", label: "2–4 Units", icon: Building },
  { id: "Multifamily", label: "Multifamily", icon: Building2 },
  { id: "Commercial", label: "Commercial", icon: Store },
];

const fundingOptions: FundingType[] = ["Purchase", "Refinance", "Bridge", "Equity"];
const timelineOptions: Timeline[] = ["ASAP", "30 days", "60 days", "Flexible"];

export default function DealQualificationForm() {
  const [submitted, setSubmitted] = useState(false);
  const [propertyType, setPropertyType] = useState<PropertyType | null>(null);
  const [fundingType, setFundingType] = useState<FundingType | null>(null);
  const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [city, setCity] = useState("");
  const [state, setState] = useState("");
  const [price, setPrice] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const submitMutation = useMutation({
    mutationFn: async (data: {
      propertyType: string;
      fundingType: string;
      timeline: string;
      city: string;
      state: string;
      price: string;
      name: string;
      email: string;
      phone: string;
    }) => {
      const response = await apiRequest("POST", "/api/submit-deal", data);
      return response.json();
    },
    onSuccess: () => {
      setSubmitted(true);
      setSubmitError(null);
    },
    onError: (error: Error) => {
      setSubmitError(error.message || "Failed to submit. Please try again.");
    }
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!acceptedTerms) return;
    
    setSubmitError(null);
    submitMutation.mutate({
      propertyType: propertyType || "",
      fundingType: fundingType || "",
      timeline: timeline || "",
      city,
      state,
      price,
      name,
      email,
      phone
    });
  };

  if (submitted) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="bg-white rounded-3xl shadow-xl p-8 md:p-12 text-center"
      >
        <div className="h-20 w-20 mx-auto rounded-full bg-[#1FAE5B]/10 flex items-center justify-center mb-6">
          <CheckCircle className="w-10 h-10 text-[#1FAE5B]" />
        </div>
        <h3 className="text-2xl md:text-3xl font-bold text-[#0B1F3B] mb-4">
          Thank You!
        </h3>
        <p className="text-lg text-[#0B1F3B]/70 max-w-md mx-auto">
          A WeFundFaster capital specialist will review your deal and contact you if it fits our criteria.
        </p>
      </motion.div>
    );
  }

  return (
    <motion.div
      id="qualification-form"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white rounded-3xl shadow-xl p-6 md:p-10"
    >
      <div className="text-center mb-8">
        <h2 className="text-2xl md:text-3xl font-bold text-[#0B1F3B] mb-2">
          Quick Deal Qualification
        </h2>
        <p className="text-[#0B1F3B]/60">
          Tell us about your funding needs
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-8">
        {/* Property Type */}
        <div>
          <label className="block text-sm font-semibold text-[#0B1F3B] mb-3">
            Property Type
          </label>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {propertyOptions.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setPropertyType(opt.id)}
                data-testid={`btn-property-${opt.id.toLowerCase().replace(/\s+/g, '-')}`}
                className={`flex flex-col items-center justify-center p-4 rounded-2xl border-2 transition-all duration-200 ${
                  propertyType === opt.id
                    ? "border-[#1FAE5B] bg-[#1FAE5B]/5 text-[#1FAE5B]"
                    : "border-gray-200 hover:border-[#0B1F3B]/20 text-[#0B1F3B]/70"
                }`}
              >
                <opt.icon className="w-6 h-6 mb-2" />
                <span className="text-xs font-medium text-center">{opt.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* City & State */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold text-[#0B1F3B] mb-2">
              City
            </label>
            <input
              type="text"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="Enter city"
              data-testid="input-city"
              className="w-full px-4 py-3 rounded-xl border-2 border-gray-200 focus:border-[#0B1F3B] focus:outline-none transition-colors"
            />
          </div>
          <div>
            <label className="block text-sm font-semibold text-[#0B1F3B] mb-2">
              State
            </label>
            <input
              type="text"
              value={state}
              onChange={(e) => setState(e.target.value)}
              placeholder="Enter state"
              data-testid="input-state"
              className="w-full px-4 py-3 rounded-xl border-2 border-gray-200 focus:border-[#0B1F3B] focus:outline-none transition-colors"
            />
          </div>
        </div>

        {/* Approximate Price */}
        <div>
          <label className="block text-sm font-semibold text-[#0B1F3B] mb-2">
            Approximate Purchase Price or Value
          </label>
          <input
            type="text"
            value={price}
            onChange={(e) => setPrice(e.target.value)}
            placeholder="$500,000"
            data-testid="input-price"
            className="w-full px-4 py-3 rounded-xl border-2 border-gray-200 focus:border-[#0B1F3B] focus:outline-none transition-colors"
          />
        </div>

        {/* Funding Type */}
        <div>
          <label className="block text-sm font-semibold text-[#0B1F3B] mb-3">
            Funding Type
          </label>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {fundingOptions.map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => setFundingType(opt)}
                data-testid={`btn-funding-${opt.toLowerCase()}`}
                className={`py-3 px-4 rounded-xl border-2 font-medium transition-all duration-200 ${
                  fundingType === opt
                    ? "border-[#1FAE5B] bg-[#1FAE5B]/5 text-[#1FAE5B]"
                    : "border-gray-200 hover:border-[#0B1F3B]/20 text-[#0B1F3B]/70"
                }`}
              >
                {opt}
              </button>
            ))}
          </div>
        </div>

        {/* Timeline */}
        <div>
          <label className="block text-sm font-semibold text-[#0B1F3B] mb-3">
            Timeline
          </label>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {timelineOptions.map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => setTimeline(opt)}
                data-testid={`btn-timeline-${opt.toLowerCase().replace(/\s+/g, '-')}`}
                className={`py-3 px-4 rounded-xl border-2 font-medium transition-all duration-200 ${
                  timeline === opt
                    ? "border-[#1FAE5B] bg-[#1FAE5B]/5 text-[#1FAE5B]"
                    : "border-gray-200 hover:border-[#0B1F3B]/20 text-[#0B1F3B]/70"
                }`}
              >
                {opt}
              </button>
            ))}
          </div>
        </div>

        {/* Contact Info */}
        <div className="space-y-4 pt-4 border-t border-gray-100">
          <h3 className="text-lg font-semibold text-[#0B1F3B]">Your Contact Info</h3>
          <div>
            <label className="block text-sm font-semibold text-[#0B1F3B] mb-2">
              Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Your full name"
              data-testid="input-name"
              className="w-full px-4 py-3 rounded-xl border-2 border-gray-200 focus:border-[#0B1F3B] focus:outline-none transition-colors"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-semibold text-[#0B1F3B] mb-2">
                Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                data-testid="input-email"
                className="w-full px-4 py-3 rounded-xl border-2 border-gray-200 focus:border-[#0B1F3B] focus:outline-none transition-colors"
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-[#0B1F3B] mb-2">
                Phone
              </label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="(555) 123-4567"
                data-testid="input-phone"
                className="w-full px-4 py-3 rounded-xl border-2 border-gray-200 focus:border-[#0B1F3B] focus:outline-none transition-colors"
              />
            </div>
          </div>
        </div>

        {/* Terms and Privacy Checkbox */}
        <div className="flex items-start gap-3 pt-2">
          <input
            type="checkbox"
            id="terms"
            checked={acceptedTerms}
            onChange={(e) => setAcceptedTerms(e.target.checked)}
            className="mt-1 h-5 w-5 rounded border-gray-300 text-[#1FAE5B] focus:ring-[#1FAE5B] cursor-pointer"
            data-testid="checkbox-accept-terms"
            required
          />
          <label htmlFor="terms" className="text-sm text-[#0B1F3B]/70 leading-relaxed cursor-pointer">
            I agree to the{" "}
            <a href="/terms.html" target="_blank" className="text-[#1FAE5B] font-semibold hover:underline">Terms of Use</a>
            {" "}and{" "}
            <a href="/privacy.html" target="_blank" className="text-[#1FAE5B] font-semibold hover:underline">Privacy Policy</a>. 
            I understand that WeFundFaster may contact me via email, phone, or SMS regarding my request.
          </label>
        </div>

        {/* Error Message */}
        {submitError && (
          <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
            {submitError}
          </div>
        )}

        {/* Submit Button */}
        <button
          type="submit"
          disabled={!acceptedTerms || submitMutation.isPending}
          data-testid="btn-submit-qualification"
          className={`w-full py-4 rounded-2xl font-bold text-lg shadow-lg transition-all flex items-center justify-center gap-2 ${
            acceptedTerms && !submitMutation.isPending
              ? "bg-[#1FAE5B] text-white shadow-[#1FAE5B]/30 hover:bg-[#1FAE5B]/90 active:scale-[0.99]" 
              : "bg-gray-200 text-gray-400 cursor-not-allowed"
          }`}
        >
          {submitMutation.isPending ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              Submitting...
            </>
          ) : (
            <>
              <Send className="w-5 h-5" />
              Submit for Review
            </>
          )}
        </button>
      </form>
    </motion.div>
  );
}
