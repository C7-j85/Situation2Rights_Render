import { motion } from "framer-motion";

export default function Section({ id, n, title, children }: { id?: string; n?: number; title: string; children: React.ReactNode }) {
  return (
    <motion.section id={id} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }} className="mt-10 scroll-mt-24">
      <h2 className="mb-4 flex items-center gap-3 text-xl font-bold text-midnight-900">
        {n !== undefined && <span className="grid h-8 w-8 place-items-center rounded-lg bg-midnight-800 text-sm text-white">{n}</span>}{title}
      </h2>
      {children}
    </motion.section>
  );
}
