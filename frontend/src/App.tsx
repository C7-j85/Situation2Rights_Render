import { AnimatePresence, motion } from "framer-motion";
import { Route, Routes, useLocation } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import Landing from "./pages/Landing";
import Analyze from "./pages/Analyze";
import ReportPage from "./pages/ReportPage";
import Explorer from "./pages/Explorer";
import Admin from "./pages/Admin";

function Page({ children }: { children: React.ReactNode }) {
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.25 }}>
      {children}
    </motion.div>
  );
}

export default function App() {
  const location = useLocation();
  return (
    <MainLayout>
      <AnimatePresence mode="wait">
        <Routes location={location} key={location.pathname}>
          <Route path="/" element={<Page><Landing /></Page>} />
          <Route path="/analyze" element={<Page><Analyze /></Page>} />
          <Route path="/report/:id" element={<Page><ReportPage /></Page>} />
          <Route path="/explorer" element={<Page><Explorer /></Page>} />
          <Route path="/admin" element={<Page><Admin /></Page>} />
          <Route path="*" element={<Page><div className="mx-auto max-w-xl py-24 text-center">Page not found.</div></Page>} />
        </Routes>
      </AnimatePresence>
    </MainLayout>
  );
}
