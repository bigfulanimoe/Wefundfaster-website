import { ReactNode, useState } from "react";
import { Link } from "wouter";
import { Phone, Mail, MessageSquare, X, ChevronDown, Menu } from "lucide-react";
import { AnimatePresence, motion } from "framer-motion";
import { 
  DropdownMenu, 
  DropdownMenuContent, 
  DropdownMenuItem, 
  DropdownMenuTrigger 
} from "@/components/ui/dropdown-menu";

export function Layout({ children }: { children: ReactNode }) {
  const [isContactOpen, setIsContactOpen] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[#F7F9FC] flex flex-col font-sans">
      {/* Top Bar */}
      <header className="bg-white border-b border-border sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 h-20 sm:h-24 flex items-center justify-between gap-4">
          <div className="flex items-center gap-8">
            <Link href="/" className="hover:opacity-90 transition-opacity">
              <img 
                src="/logo.jpeg?v=2" 
                alt="WeFundFaster" 
                className="h-14 sm:h-16 w-auto"
                data-testid="img-logo"
              />
            </Link>
            
            {/* Desktop Navigation */}
            <nav className="hidden md:flex items-center gap-6">
              <DropdownMenu>
                <DropdownMenuTrigger className="flex items-center gap-1 font-semibold text-[#0B1F3B] hover:text-[#1FAE5B] transition-colors focus:outline-none">
                  Loan Types <ChevronDown className="w-4 h-4" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start" className="w-56 p-2 rounded-2xl shadow-xl border-border">
                  <DropdownMenuItem asChild>
                    <Link href="/fix-and-flip" className="cursor-pointer font-medium p-3 rounded-xl focus:bg-[#1FAE5B]/10 focus:text-[#1FAE5B]">Fix & Flip Loans</Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link href="/dscr" className="cursor-pointer font-medium p-3 rounded-xl focus:bg-[#1FAE5B]/10 focus:text-[#1FAE5B]">DSCR Rental Loans</Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link href="/bridge-loans" className="cursor-pointer font-medium p-3 rounded-xl focus:bg-[#1FAE5B]/10 focus:text-[#1FAE5B]">Bridge Loans</Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link href="/refinance" className="cursor-pointer font-medium p-3 rounded-xl focus:bg-[#1FAE5B]/10 focus:text-[#1FAE5B]">Refinance Loans</Link>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
              <Link href="/#qualification" className="font-semibold text-[#0B1F3B] hover:text-[#1FAE5B] transition-colors">Get Funded</Link>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <a 
              href="tel:816-610-8175"
              className="flex items-center gap-2 px-4 py-2 rounded-full bg-primary/5 text-primary hover:bg-primary hover:text-white transition-all font-semibold text-sm"
            >
              <Phone className="w-4 h-4" />
              <span className="hidden sm:inline">816-610-8175</span>
              <span className="sm:hidden">Call</span>
            </a>
            
            {/* Mobile Menu Button */}
            <button 
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              className="md:hidden p-2 text-[#0B1F3B] hover:bg-gray-100 rounded-lg transition-colors"
            >
              <Menu className="w-6 h-6" />
            </button>
          </div>
        </div>
        
        {/* Mobile Navigation */}
        <AnimatePresence>
          {isMobileMenuOpen && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="md:hidden border-t border-border bg-white overflow-hidden"
            >
              <div className="p-4 space-y-4">
                <div className="font-bold text-xs uppercase tracking-widest text-muted-foreground mb-2">Loan Types</div>
                <Link href="/fix-and-flip" onClick={() => setIsMobileMenuOpen(false)} className="block py-2 font-semibold text-[#0B1F3B]">Fix & Flip Loans</Link>
                <Link href="/dscr" onClick={() => setIsMobileMenuOpen(false)} className="block py-2 font-semibold text-[#0B1F3B]">DSCR Rental Loans</Link>
                <Link href="/bridge-loans" onClick={() => setIsMobileMenuOpen(false)} className="block py-2 font-semibold text-[#0B1F3B]">Bridge Loans</Link>
                <Link href="/refinance" onClick={() => setIsMobileMenuOpen(false)} className="block py-2 font-semibold text-[#0B1F3B]">Refinance Loans</Link>
                <hr className="border-border" />
                <Link href="/#qualification" onClick={() => setIsMobileMenuOpen(false)} className="block py-2 font-bold text-[#1FAE5B]">Get Funded Now</Link>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
        
        {/* Trust Banner */}
        <div className="bg-[#0B1F3B] text-white py-2 px-4 text-center text-xs sm:text-sm font-medium">
          Where Real Estate Investors go to Get Funded --Fast
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-grow flex flex-col">
        {children}
      </main>

      {/* Footer */}
      <footer className="bg-[#0B1F3B] text-white mt-auto py-12">
        <div className="max-w-7xl mx-auto px-4 text-center">
          <div className="mb-6 flex justify-center gap-6">
            <a href="tel:816-610-8175" className="text-white/70 hover:text-[#1FAE5B] transition-colors">
              <Phone className="w-6 h-6" />
            </a>
            <a href="mailto:acquisitions@wefundfaster.com" className="text-white/70 hover:text-[#1FAE5B] transition-colors">
              <Mail className="w-6 h-6" />
            </a>
          </div>
          <div className="text-sm text-white/70 max-w-2xl mx-auto leading-relaxed mb-6 space-y-3">
            <p>
              <strong>Contact:</strong> <a href="mailto:acquisitions@wefundfaster.com" className="text-[#1FAE5B] hover:underline">acquisitions@wefundfaster.com</a> | <a href="tel:816-610-8175" className="text-[#1FAE5B] hover:underline">816-610-8175</a>
            </p>
            <p className="text-xs text-white/50 border-t border-white/10 pt-3 mt-3">
              WeFundFaster connects real estate investors with funding options. We are not a bank or direct lender. Loan terms vary by lender and borrower qualifications.
            </p>
            <p>
              © {new Date().getFullYear()} WeFundFaster. All rights reserved.
            </p>
          </div>
          <div className="flex justify-center gap-6 text-sm">
            <a 
              href="/privacy.html" 
              className="text-white/60 hover:text-[#1FAE5B] transition-colors"
              data-testid="link-privacy-policy"
            >
              Privacy Policy
            </a>
            <a 
              href="/terms.html" 
              className="text-white/60 hover:text-[#1FAE5B] transition-colors"
              data-testid="link-terms-of-use"
            >
              Terms of Use
            </a>
          </div>
        </div>
      </footer>

      {/* Floating Action Button */}
      <div className="fixed bottom-6 right-6 z-50">
        <button
          onClick={() => setIsContactOpen(true)}
          className="h-14 w-14 rounded-full bg-[#1FAE5B] text-white shadow-lg shadow-[#1FAE5B]/30 flex items-center justify-center hover:scale-110 active:scale-95 transition-all duration-300"
        >
          <MessageSquare className="w-7 h-7" />
        </button>
      </div>

      {/* Contact Modal */}
      <AnimatePresence>
        {isContactOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setIsContactOpen(false)}
              className="fixed inset-0 bg-black/40 backdrop-blur-sm z-50"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.9, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.9, y: 20 }}
              className="fixed bottom-24 right-6 w-80 bg-white rounded-2xl shadow-2xl p-6 z-50 border border-border"
            >
              <div className="flex justify-between items-start mb-4">
                <h3 className="font-bold text-lg text-primary">Need help?</h3>
                <button 
                  onClick={() => setIsContactOpen(false)}
                  className="text-muted-foreground hover:text-primary"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
              <p className="text-muted-foreground mb-6">
                Text or email us anytime. We're here to help you get funded.
              </p>
              <div className="space-y-3">
                <a 
                  href="tel:816-610-8175"
                  className="flex items-center justify-center gap-2 w-full py-3 rounded-xl bg-primary text-white font-semibold hover:bg-primary/90 transition-colors"
                >
                  <Phone className="w-4 h-4" />
                  Call or Text
                </a>
                <a 
                  href="mailto:acquisitions@wefundfaster.com"
                  className="flex items-center justify-center gap-2 w-full py-3 rounded-xl bg-secondary text-white font-semibold hover:bg-secondary/90 transition-colors"
                >
                  <Mail className="w-4 h-4" />
                  Email Us
                </a>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
