import { useState } from "react";
import { PERSON, when } from "@/lib/local";
import { PEOPLE } from "@/lib/model";
import type { StudyScopes } from "@/lib/studies";
import { Select } from "./ui";

export function useStudyScope<T>(data: StudyScopes<T>) {
  const [value, onChange] = useState("all");
  const reader = PEOPLE.find(who => who === value);
  return {
    scope: reader ? data.readers[reader] : data.dates[value] ?? data.overall,
    individual: reader !== undefined,
    filter: { value, onChange, dates: Object.keys(data.dates).sort() },
  };
}

export function StudyFilter({ label, dateLabel = "Practice date", value, onChange, dates }: {
  label: string; dateLabel?: string; value: string; onChange: (value: string) => void; dates: string[];
}) {
  return <Select aria-label={label} value={value} onChange={event => onChange(event.target.value)}>
    <option value="all">All readers and dates</option>
    <optgroup label="Reader">{PEOPLE.map(who =>
      <option key={who} value={who}>{PERSON[who].name}</option>)}</optgroup>
    <optgroup label={dateLabel}>{dates.map(date =>
      <option key={date} value={date}>{when(date)}</option>)}</optgroup>
  </Select>;
}
