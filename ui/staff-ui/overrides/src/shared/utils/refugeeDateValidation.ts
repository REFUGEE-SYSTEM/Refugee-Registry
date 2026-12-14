export const MIN_VALID_YEAR = 1906;
export const MAX_EXPIRY_YEAR = 2035;
export const MAX_BIRTH_AGE_YEARS = 120;

export interface ParsedYmd {
  year: number;
  month: number;
  day: number;
}

export function todayYmd(): ParsedYmd {
  const now = new Date();
  return {
    year: now.getFullYear(),
    month: now.getMonth() + 1,
    day: now.getDate(),
  };
}

export function parseYmd(raw: unknown): ParsedYmd | null {
  if (raw === null || raw === undefined) return null;
  const text = String(raw).trim();
  if (!text) return null;

  let year: number;
  let month: number;
  let day: number;

  const isoMatch = text.match(/^(\d{4})-(\d{2})-(\d{2})/);
  const dmyMatch = text.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (isoMatch) {
    year = Number(isoMatch[1]);
    month = Number(isoMatch[2]);
    day = Number(isoMatch[3]);
  } else if (dmyMatch) {
    day = Number(dmyMatch[1]);
    month = Number(dmyMatch[2]);
    year = Number(dmyMatch[3]);
  } else {
    return null;
  }

  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  const probe = new Date(year, month - 1, day);
  if (
    probe.getFullYear() !== year ||
    probe.getMonth() + 1 !== month ||
    probe.getDate() !== day
  ) {
    return null;
  }
  return { year, month, day };
}

export function compareYmd(a: ParsedYmd, b: ParsedYmd): number {
  if (a.year !== b.year) return a.year < b.year ? -1 : 1;
  if (a.month !== b.month) return a.month < b.month ? -1 : 1;
  if (a.day !== b.day) return a.day < b.day ? -1 : 1;
  return 0;
}

export function computeCompletedYears(from: ParsedYmd, to: ParsedYmd): number {
  let years = to.year - from.year;
  if (to.month < from.month || (to.month === from.month && to.day < from.day)) {
    years -= 1;
  }
  return years;
}

export function computeCompletedMonths(from: ParsedYmd, to: ParsedYmd): number {
  let months = (to.year - from.year) * 12 + (to.month - from.month);
  if (to.day < from.day) {
    months -= 1;
  }
  return months;
}

export function formatAgeDisplay(dobRaw: unknown): string {
  const dob = parseYmd(dobRaw);
  if (!dob) return '';
  const today = todayYmd();
  if (compareYmd(dob, today) > 0) return '';
  const years = computeCompletedYears(dob, today);
  if (years < 0) return '';
  if (years === 0) {
    const months = Math.max(0, computeCompletedMonths(dob, today));
    return `${months} ${months === 1 ? 'month' : 'months'}`;
  }
  return String(years);
}

export function formatAgeAtArrivalHelper(dob: ParsedYmd, arrival: ParsedYmd): string {
  const years = computeCompletedYears(dob, arrival);
  if (years <= 0) {
    const months = Math.max(0, computeCompletedMonths(dob, arrival));
    return `${months} ${months === 1 ? 'month' : 'months'}`;
  }
  return `${years} ${years === 1 ? 'year' : 'years'}`;
}

export interface ArrivalValidationResult {
  error: string | null;
  helperText: string | null;
  warning: string | null;
  ageAtArrivalYears: number | null;
  currentAgeYears: number | null;
}

export function validateArrivalAgainstDob(
  dobRaw: unknown,
  arrivalRaw: unknown,
): ArrivalValidationResult {
  const dob = parseYmd(dobRaw);
  const arrival = parseYmd(arrivalRaw);
  const today = todayYmd();
  const currentAgeYears = dob && compareYmd(dob, today) <= 0 ? computeCompletedYears(dob, today) : null;

  if (!arrival) {
    return {
      error: null,
      helperText: !dob ? 'Please enter date of birth first.' : null,
      warning: null,
      ageAtArrivalYears: null,
      currentAgeYears,
    };
  }

  if (!dob) {
    return {
      error: 'Please enter date of birth first.',
      helperText: null,
      warning: null,
      ageAtArrivalYears: null,
      currentAgeYears: null,
    };
  }

  if (arrival.year < MIN_VALID_YEAR || arrival.year > today.year) {
    return {
      error: `Year must be between ${MIN_VALID_YEAR} and ${today.year}.`,
      helperText: null,
      warning: null,
      ageAtArrivalYears: null,
      currentAgeYears,
    };
  }

  if (compareYmd(arrival, today) > 0) {
    return {
      error: 'Arrival date cannot be in the future.',
      helperText: null,
      warning: null,
      ageAtArrivalYears: null,
      currentAgeYears,
    };
  }

  if (compareYmd(arrival, dob) < 0) {
    return {
      error: 'Arrival date cannot be before date of birth.',
      helperText: null,
      warning: null,
      ageAtArrivalYears: null,
      currentAgeYears,
    };
  }

  const ageAtArrivalYears = computeCompletedYears(dob, arrival);
  const lengthOfStayYears = computeCompletedYears(arrival, today);
  if (
    currentAgeYears !== null &&
    (ageAtArrivalYears < 0 || ageAtArrivalYears > currentAgeYears || lengthOfStayYears > currentAgeYears)
  ) {
    return {
      error: 'Arrival date cannot be before date of birth.',
      helperText: null,
      warning: null,
      ageAtArrivalYears: null,
      currentAgeYears,
    };
  }

  return {
    error: null,
    helperText: `Age at arrival: ${formatAgeAtArrivalHelper(dob, arrival)}.`,
    warning: ageAtArrivalYears === 0 ? 'Arrival at age 0 (possibly born in host country).' : null,
    ageAtArrivalYears,
    currentAgeYears,
  };
}
