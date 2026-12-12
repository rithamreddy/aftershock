import { Demo } from "@/components/Demo";
import type { Fixture } from "@/lib/types";
// shortcut: swap to the verified fixture (Role A's building.json) once the data contract is approved.
import fixture from "@/fixtures/building.sample.json";
import s from "@/components/ui.module.css";

export default function Home() {
  return (
    <main className={s.main}>
      <header>
        <h1>AFTERSHOCK</h1>
        <p className={s.lede}>What public records do, and do not, say about one San Francisco soft-story building.</p>
      </header>
      <Demo data={fixture as Fixture} />
      <footer className={s.small}>Not an engineering assessment. Ask a qualified professional before making decisions about a building.</footer>
    </main>
  );
}
