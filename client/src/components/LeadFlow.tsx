import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useLocation } from "wouter";
import { Home, RefreshCw, Banknote, Building2, Building, Store } from "lucide-react";
import { useCreateLead } from "@/hooks/use-leads";
import { useToast } from "@/hooks/use-toast";

type FundingType = "Buy" | "Refinance" | "Cash Out";
type AssetType = "Single" | "2-4 Units" | "Multifamily" | "Commercial";

const Step1Options = [
  { 
    id: "Buy", 
    label: "BUY / ACQUIRE", 
    sub: "Purchase a new property",
    icon: Home 
  },
  { 
    id: "Refinance", 
    label: "REFINANCE", 
    sub: "Lower your rate or term",
    icon: RefreshCw 
  },
  { 
    id: "Cash Out", 
    label: "CASH OUT", 
    sub: "Access your equity",
    icon: Banknote 
  },
] as const;

const Step2Options = [
  { 
    id: "Single", 
    label: "Single-Family", 
    sub: "1 Unit",
    icon: Home 
  },
  { 
    id: "2-4 Units", 
    label: "2–4 Units", 
    sub: "Small Multi",
    icon: Building 
  },
  { 
    id: "Multifamily", 
    label: "Multifamily", 
    sub: "5+ Units",
    icon: Building2 
  },
  { 
    id: "Commercial", 
    label: "Commercial", 
    sub: "Mixed-Use / Other",
    icon: Store 
  },
] as const;

export default function LeadFlow() {
  const [step, setStep] = useState<1 | 2>(1);
  const [fundingType, setFundingType] = useState<FundingType | null>(null);
  const [assetType, setAssetType] = useState<AssetType | null>(null);
  const [, setLocation] = useLocation();
  const { toast } = useToast();
  
  const createLead = useCreateLead();

  const handleStep1 = (type: FundingType) => {
    setFundingType(type);
    setStep(2);
  };

  const handleStep2 = async (type: AssetType) => {
    setAssetType(type);
    // Submit the partial lead immediately or carry state to next page?
    // Requirement says "Continue" button on Step 2 navigates to "/deal-intake"
    // We will save to local state/URL params or submit a draft.
    // For this flow, let's create the lead record and then redirect.
    
    if (!fundingType) return;

    try {
      await createLead.mutateAsync({
        fundingType,
        assetType: type
      });
      setLocation("/deal-intake");
    } catch (error) {
      toast({
        title: "Error",
        description: "Something went wrong. Please try again.",
        variant: "destructive"
      });
    }
  };

  const variants = {
    enter: (direction: number) => ({
      x: direction > 0 ? 50 : -50,
      opacity: 0
    }),
    center: {
      zIndex: 1,
      x: 0,
      opacity: 1
    },
    exit: (direction: number) => ({
      zIndex: 0,
      x: direction < 0 ? 50 : -50,
      opacity: 0
    })
  };

  return (
    <div className="w-full max-w-2xl mx-auto px-4 py-8">
      <AnimatePresence mode="wait" custom={step}>
        {step === 1 ? (
          <motion.div
            key="step1"
            custom={1}
            variants={variants}
            initial="enter"
            animate="center"
            exit="exit"
            transition={{ duration: 0.3, ease: "easeInOut" }}
            className="space-y-6"
          >
            <div className="text-center space-y-2 mb-8">
              <h2 className="text-3xl md:text-4xl font-bold text-primary">
                Select the type of real estate funding you're looking for
              </h2>
              <p className="text-muted-foreground text-lg">
                Choose an option to get started
              </p>
            </div>

            <div className="grid grid-cols-1 gap-4">
              {Step1Options.map((opt) => (
                <button
                  key={opt.id}
                  onClick={() => handleStep1(opt.id as FundingType)}
                  className="group relative flex items-center p-6 bg-white rounded-2xl border-2 border-transparent shadow-lg shadow-primary/5 hover:border-secondary hover:shadow-secondary/10 transition-all duration-200 active:scale-[0.99]"
                >
                  <div className="h-14 w-14 rounded-full bg-primary/5 flex items-center justify-center text-primary group-hover:bg-secondary group-hover:text-white transition-colors duration-200">
                    <opt.icon className="w-7 h-7" />
                  </div>
                  <div className="ml-5 text-left">
                    <h3 className="text-xl font-bold text-primary group-hover:text-primary/90">
                      {opt.label}
                    </h3>
                    <p className="text-muted-foreground group-hover:text-primary/70">
                      {opt.sub}
                    </p>
                  </div>
                  <div className="absolute right-6 opacity-0 group-hover:opacity-100 transition-opacity text-secondary">
                    →
                  </div>
                </button>
              ))}
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="step2"
            custom={2}
            variants={variants}
            initial="enter"
            animate="center"
            exit="exit"
            transition={{ duration: 0.3, ease: "easeInOut" }}
            className="space-y-6"
          >
            <div className="text-center space-y-2 mb-8">
              <button 
                onClick={() => setStep(1)}
                className="text-sm text-muted-foreground hover:text-primary mb-2 flex items-center justify-center gap-1 mx-auto"
              >
                ← Back
              </button>
              <h2 className="text-3xl md:text-4xl font-bold text-primary">
                What type of asset?
              </h2>
              <p className="text-muted-foreground text-lg">
                Select the property type
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {Step2Options.map((opt) => (
                <button
                  key={opt.id}
                  onClick={() => handleStep2(opt.id as AssetType)}
                  disabled={createLead.isPending}
                  className="group flex flex-col items-center justify-center p-8 bg-white rounded-2xl border-2 border-transparent shadow-lg shadow-primary/5 hover:border-secondary hover:shadow-secondary/10 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed h-48"
                >
                  <div className="h-16 w-16 rounded-full bg-primary/5 flex items-center justify-center text-primary group-hover:bg-secondary group-hover:text-white transition-colors duration-200 mb-4">
                    <opt.icon className="w-8 h-8" />
                  </div>
                  <h3 className="text-lg font-bold text-primary text-center">
                    {opt.label}
                  </h3>
                  <p className="text-sm text-muted-foreground text-center mt-1">
                    {opt.sub}
                  </p>
                </button>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
