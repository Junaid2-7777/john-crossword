import { Check, Circle, CircleAlert, LoaderCircle, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { duration, message, n, post, request, stamp, useApp } from "@/lib/local";
import { Problem } from "./ui";

const steps = [
  ["training", "Five training days and control"],
  ["audit", "Frozen follow-up"],
  ["finals", "Three final puzzles"],
  ["protocol", "Date, settings and proof records"],
  ["page", "One-page report"],
] as const;

export type Verification = {
  status: "idle" | "running" | "failed" | "stopped" | "passed";
  completed: { step: string; digest: string; wire_checks?: number; replayed_plays?: number; attempts?: number }[];
  elapsed: number | null; finished: string | null; error: string | null;
};
const url = "/api/verification";

export function VerifyResults() {
  const { boot, busy } = useApp();
  const [check, set] = useState<Verification>();
  const [pending, submit] = useState(false);
  const [error, problem] = useState("");
  const [reload, refresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function read() {
      try {
        const result = await request<Verification>(url, { signal: controller.signal });
        if (controller.signal.aborted) return;
        set(result);
        if (result.status === "running") timer = setTimeout(read, 600);
      } catch (e) {
        if (!controller.signal.aborted) problem(message(e));
      }
    }
    void read();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [reload]);

  async function start() {
    submit(true); problem("");
    try { set(await post<Verification>(boot, url, {})); }
    catch (e) { problem(message(e)); }
    finally { submit(false); refresh(x => x + 1); }
  }

  const running = pending || check?.status === "running";
  const passed = check?.status === "passed";
  const next = check?.completed.length ?? 0;
  const live = running ? "Verifying" : passed ? "All checks passed" : check?.status === "failed" ? "Verification failed" : "Verify locally";
  return <section className="study-block verify-local">
    <div className="between">
      <h3 aria-live="polite"><ShieldCheck />{live}</h3>
      {check?.elapsed != null && <span className="quiet">{duration(check.elapsed)}</span>}
    </div>
    {check && check.status !== "idle" && <ol aria-label="Verification steps">
      {steps.map(([id, label], i) => {
        const done = check.completed[i];
        const here = i === next && check.status === "running";
        const failed = i === next && check.status === "failed";
        const Icon = done ? Check : here ? LoaderCircle : failed ? CircleAlert : Circle;
        return <li key={id} className={done ? "complete" : here ? "working" : failed ? "failed" : ""}
          aria-current={here ? "step" : undefined}>
          <Icon aria-hidden="true" className={here ? "spin" : ""} />
          <span><span className="sr-only">{done ? "Passed" : here ? "Checking" : failed ? "Failed" : "Pending"} · </span>
            {label}</span>
          {done?.wire_checks && <small>{done.wire_checks} boards · {n(done.attempts!)} attempts</small>}
        </li>;
      })}
    </ol>}
    {passed && check.finished && <p className="quiet">{stamp(check.finished)} · {n(check.completed.reduce(
      (sum, row) => sum + (row.replayed_plays || 0), 0))} independent reader sessions replayed on this computer.</p>}
    {check?.error && <Problem>{check.error}</Problem>}
    {error && <Problem retry={() => { problem(""); refresh(x => x + 1); }}>{error}</Problem>}
    <p>{running ? "You can close this panel and return while the check runs." :
      busy ? "Finish the active run before starting verification." :
      "Rebuild the clues from saved news, replay the readers and run the original checker. This leaves training and run counts unchanged."}</p>
    {!running && check && <button type="button" className="secondary" onClick={start} disabled={busy}>
      <ShieldCheck />{check.status === "idle" ? "Run local check" : "Check again"}</button>}
  </section>;
}
