'use client';

import { useEffect, useMemo, useRef, useState, type ComponentProps } from 'react';
import { createPortal } from 'react-dom';
import {
  DateInputWidget,
  FileInputWidget,
  NumberInputWidget,
  SelectWidget,
  WidgetProvider,
  WIDGET_TYPES,
  getValueByPath,
  owtFieldInputClass,
  setValue,
  setValues,
  useBaseWidget,
  useWidgetContext,
  widgetRegistry,
  type BaseWidgetConfig,
} from '@openg2p/registry-widgets';
import { useTranslations } from 'next-intl';
import { useDispatch, useSelector } from 'react-redux';
import { useRuntimeConfig } from '@/context/RuntimeConfigContext';
import { dataSourceRequestHandler } from '@/shared/services';
import { brandingToWidgetTheme } from './brandingToWidgetTheme';
import {
  MAX_BIRTH_AGE_YEARS,
  MAX_EXPIRY_YEAR,
  MIN_VALID_YEAR,
  type ProgrammeDates,
  computeCompletedYears,
  formatAgeDisplay,
  parseYmd,
  todayYmd,
  validateArrivalAgainstDob,
  validateEnrolmentDateAgainstProgramme,
  validateExitDateAgainstEnrolment,
} from '../utils/refugeeDateValidation';

let pbmsProgramsPromise: Promise<Record<string, ProgrammeDates>> | null = null;
let pbmsProgramsCache: Record<string, ProgrammeDates> | null = null;

function loadPbmsProgramDates(forceRefresh = false): Promise<Record<string, ProgrammeDates>> {
  if (pbmsProgramsCache && !forceRefresh) return Promise.resolve(pbmsProgramsCache);
  if (!pbmsProgramsPromise || forceRefresh) {
    pbmsProgramsPromise = fetch('/api/pbms/programs', { cache: 'no-store' })
      .then((res) => (res.ok ? res.json() : { programs: [] }))
      .then((data) => {
        const map: Record<string, ProgrammeDates> = {};
        for (const p of data?.programs || []) {
          const dates: ProgrammeDates = {
            createDate: p?.create_date || null,
            closingDate: p?.closing_date || null,
            status: p?.program_status ? String(p.program_status).trim().toUpperCase() : null,
          };
          if (p?.program_mnemonic) map[String(p.program_mnemonic).trim().toLowerCase()] = dates;
          if (p?.value_id) map[String(p.value_id).trim().toLowerCase()] = dates;
        }
        pbmsProgramsCache = map;
        return map;
      })
      .catch(() => pbmsProgramsCache || {});
  }
  return pbmsProgramsPromise;
}

function usePbmsProgramDates(): Record<string, ProgrammeDates> {
  const [map, setMap] = useState<Record<string, ProgrammeDates>>(() => pbmsProgramsCache || {});
  useEffect(() => {
    let active = true;
    loadPbmsProgramDates(true).then((res) => {
      if (active) setMap(res);
    });
    return () => {
      active = false;
    };
  }, []);
  return map;
}

type AgeWidgetConfig = BaseWidgetConfig & {
  'widget-age-source'?: { id?: string; path?: string };
};

type CustomSelectConfig = BaseWidgetConfig & {
  'widget-placeholder'?: string;
  'widget-data-tooltip'?: string;
};

const REFUGEE_REG_ID = 'a0000000-0000-0000-0000-000000000002';
const PROGRAMME_RECORDS_PATH = 'a0000000-0000-0000-0000-000000000010.records';

function AgeWidget({ config }: { config: AgeWidgetConfig }) {
  const { t } = useWidgetContext();
  const values = useSelector((state: { widget: { values: Record<string, unknown> } }) => state.widget.values);
  const source = config['widget-age-source'] || {};

  let rawDob = source.id ? values[source.id] : undefined;
  if ((rawDob === null || rawDob === undefined || rawDob === '') && source.path) {
    rawDob = getValueByPath(values, source.path);
  }
  const ageText = formatAgeDisplay(rawDob);
  const rawLabel = config['widget-label'] || 'age';
  const label = t && t(rawLabel) ? t(rawLabel) : rawLabel;

  if (config['widget-readonly']) {
    return (
      <div className="mb-[10px] TextDisplayWidget flex flex-col sm:flex-row sm:items-start">
        {label && (
          <div
            className="text-base owt-field-label font-medium md:min-w-[120px] sm:pr-4 mb-1 sm:mb-0"
            style={{ fontFamily: 'Roboto, sans-serif' }}
            title={label}
          >
            {label}:
          </div>
        )}
        <div className="flex-1">
          <div className="text-base owt-text font-medium">{ageText || '-'}</div>
        </div>
      </div>
    );
  }

  return (
    <div className="mb-[10px]">
      <div className="flex flex-col sm:flex-row sm:items-start">
        <label className="text-base font-medium owt-field-label md:min-w-[120px] sm:pr-4 sm:pt-1 mb-1 sm:mb-0">
          {label}
        </label>
        <div className="flex-1 min-w-0">
          <input
            type="text"
            value={ageText}
            readOnly
            tabIndex={-1}
            aria-readonly="true"
            className={owtFieldInputClass({
              error: false,
              disabled: true,
              className: 'w-full sm:w-[180px] max-w-full h-[30px] px-3 owt-shadow-sm',
            })}
            style={{ borderRadius: '10px' }}
          />
        </div>
      </div>
    </div>
  );
}

function clearDialogSiblings(
  dispatch: ReturnType<typeof useDispatch>,
  widgetId: string,
  columns: string[],
) {
  const dashIdx = widgetId.lastIndexOf('-');
  if (dashIdx < 0) return;
  const prefix = widgetId.slice(0, dashIdx + 1);
  for (const col of columns) {
    dispatch(setValue({ widgetId: `${prefix}${col}`, value: null }));
  }
}

function FilteredProgrammeSelectWidget({ config }: { config: CustomSelectConfig }) {
  const dispatch = useDispatch();
  const {
    value,
    error,
    touched,
    isEnabled,
    isRequired,
    onChange,
    onBlur,
    dataSourceOptions,
    loading,
    config: widgetConfig,
  } = useBaseWidget({ config });
  const { t } = useWidgetContext();
  const values = useSelector((state: { widget: { values: Record<string, unknown> } }) => state.widget.values);
  const pbmsProgramInfo = usePbmsProgramDates();

  const excludedProgrammes = useMemo(() => {
    const rawRows =
      (getValueByPath(values, PROGRAMME_RECORDS_PATH) as Array<Record<string, unknown>> | undefined) ??
      (values['programme_enrolment_table'] as Array<Record<string, unknown>> | undefined) ??
      [];
    if (!Array.isArray(rawRows)) return new Set<string>();
    const current = value === null || value === undefined ? '' : String(value);
    const set = new Set<string>();
    for (const row of rawRows) {
      if (!row || row.edit_action === 'DELETE') continue;
      const prog = row.programme;
      if (prog !== null && prog !== undefined && String(prog) !== '' && String(prog) !== current) {
        set.add(String(prog));
      }
    }
    return set;
  }, [values, value]);

  if (widgetConfig['widget-readonly']) {
    return <SelectWidget config={config} />;
  }

  const options = dataSourceOptions.filter((opt) => {
    if (excludedProgrammes.has(String(opt.value))) return false;
    const valKey = String(opt.value ?? '').trim().toLowerCase();
    const lblKey = String(opt.label ?? '').trim().toLowerCase();
    const info = pbmsProgramInfo[valKey] ?? pbmsProgramInfo[lblKey];
    if (info && info.status && info.status !== 'ACTIVE') return false;
    return true;
  });
  const rawLabel = widgetConfig['widget-label'] || 'programme_enrolled';
  const label = t && t(rawLabel) ? t(rawLabel) : rawLabel;

  return (
    <div className="mb-[10px]">
      <div className="flex flex-col sm:flex-row sm:items-start">
        <label className="text-base font-medium owt-field-label md:min-w-[120px] sm:pr-4 sm:pt-1 mb-1 sm:mb-0">
          {label}
          {isRequired && <span className="text-red-500 ml-1">*</span>}
        </label>
        <div className="flex-1 min-w-0">
          <select
            value={value === undefined || value === null ? '' : String(value)}
            onChange={(e) => {
              const rawValue = e.target.value;
              if (rawValue === '') {
                onChange(null);
              } else {
                const selectedOption = options.find((opt) => String(opt.value) === rawValue);
                onChange(selectedOption ? selectedOption.value : rawValue);
              }
              const wid = widgetConfig['widget-id'] || '';
              if (wid) {
                clearDialogSiblings(dispatch, wid, ['enrolment_date', 'exit_date', 'exit_reason']);
              }
            }}
            onBlur={onBlur}
            disabled={!isEnabled || loading || widgetConfig['widget-readonly']}
            className={owtFieldInputClass({
              error: (touched && error.length > 0) || Boolean(widgetConfig['widget-required'] && (!value || value === '')),
              disabled: !isEnabled || loading || widgetConfig['widget-readonly'],
              className: 'w-full sm:w-[180px] max-w-full h-[30px] px-3 owt-shadow-sm',
            })}
            style={{ borderRadius: '10px' }}
          >
            <option value="">{t?.('common.select') || 'Select'}</option>
            {options.map((opt) => (
              <option key={String(opt.value)} value={String(opt.value)}>
                {t && t(String(opt.label)) ? t(String(opt.label)) : String(opt.label)}
              </option>
            ))}
          </select>
          {loading && <p className="text-sm owt-text-muted mt-1">{t?.('common.loadingOptions')}</p>}
          {touched && error.length > 0 && <p className="owt-field-error text-sm mt-1">{error[0]}</p>}
        </div>
      </div>
    </div>
  );
}

function CustomSelectWidget({ config }: { config: CustomSelectConfig }) {
  const dispatch = useDispatch();
  const widgetId = config['widget-id'] || '';
  const dataPath = config['widget-data-path'];

  if (widgetId.startsWith('programme_enrolment_table-dlg-') && widgetId.endsWith('-programme')) {
    return <FilteredProgrammeSelectWidget config={config} />;
  }

  if (widgetId === 'legal_status' || (typeof dataPath === 'string' && dataPath.endsWith('.legal_status'))) {
    return (
      <div
        onChange={() => {
          dispatch(setValue({ widgetId: 'rsd_application_date', value: null }));
          dispatch(setValues({ [REFUGEE_REG_ID]: { rsd_application_date: null } }));
        }}
      >
        <SelectWidget config={config} />
      </div>
    );
  }

  if (widgetId.startsWith('identity_document_table-dlg-') && widgetId.endsWith('-document_type')) {
    return (
      <div
        onChange={() => {
          clearDialogSiblings(dispatch, widgetId, ['document_number', 'issue_date', 'expiry_date']);
        }}
      >
        <SelectWidget config={config} />
      </div>
    );
  }

  if (widgetId.startsWith('specific_needs_table-dlg-') && widgetId.endsWith('-need_category')) {
    return (
      <div
        onChange={() => {
          clearDialogSiblings(dispatch, widgetId, ['date_identified', 'notes']);
        }}
      >
        <SelectWidget config={config} />
      </div>
    );
  }

  if (widgetId.startsWith('uasc_child_table-dlg-') && widgetId.endsWith('-unaccompanied_separated_status')) {
    return (
      <div
        onChange={() => {
          clearDialogSiblings(dispatch, widgetId, ['child_count']);
        }}
      >
        <SelectWidget config={config} />
      </div>
    );
  }

  return <SelectWidget config={config} />;
}

function ValidatedDateWidget({ config }: { config: BaseWidgetConfig }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [segmentError, setSegmentError] = useState<string | null>(null);
  const [errorSlot, setErrorSlot] = useState<HTMLElement | null>(null);
  const values = useSelector((state: { widget: { values: Record<string, unknown> } }) => state.widget.values);

  const widgetId = config['widget-id'] || '';
  const rawDataPath = config['widget-data-path'];
  const isBirthDate =
    widgetId === 'birth_date' ||
    (typeof rawDataPath === 'string' && rawDataPath.endsWith('.birth_date'));
  const isArrivalDate =
    widgetId === 'arrival_date' ||
    (typeof rawDataPath === 'string' && rawDataPath.endsWith('.arrival_date'));
  const isExpiryDate =
    widgetId === 'expiry_date' ||
    widgetId.endsWith('-expiry_date') ||
    (typeof rawDataPath === 'string' && rawDataPath.endsWith('.expiry_date'));
  const isEnrolmentDate =
    widgetId === 'enrolment_date' ||
    widgetId.endsWith('-enrolment_date') ||
    (typeof rawDataPath === 'string' && rawDataPath.endsWith('.enrolment_date'));
  const isExitDate =
    widgetId === 'exit_date' ||
    widgetId.endsWith('-exit_date') ||
    (typeof rawDataPath === 'string' && rawDataPath.endsWith('.exit_date'));
  const isPastOnly = config['widget-data-format']?.dateConstraint === 'past-only';

  const pbmsProgramDates = usePbmsProgramDates();
  const programmeWidgetId =
    widgetId.startsWith('programme_enrolment_table-dlg-') && widgetId.endsWith('-enrolment_date')
      ? `${widgetId.slice(0, widgetId.lastIndexOf('-') + 1)}programme`
      : '';
  const selectedProgramme = programmeWidgetId
    ? String(values[programmeWidgetId] ?? '').trim().toLowerCase()
    : '';
  const selectedProgrammeDates = selectedProgramme ? pbmsProgramDates[selectedProgramme] ?? null : null;

  const enrolmentWidgetId =
    widgetId.startsWith('programme_enrolment_table-dlg-') && widgetId.endsWith('-exit_date')
      ? `${widgetId.slice(0, widgetId.lastIndexOf('-') + 1)}enrolment_date`
      : '';
  const siblingEnrolmentDate = enrolmentWidgetId ? values[enrolmentWidgetId] : undefined;

  const rawBirthDate =
    values['birth_date'] ?? getValueByPath(values, `${REFUGEE_REG_ID}.birth_date`);
  const rawArrivalDate =
    values['arrival_date'] ?? getValueByPath(values, `${REFUGEE_REG_ID}.arrival_date`);
  const rawWidgetValue =
    (widgetId ? values[widgetId] : undefined) ??
    (typeof rawDataPath === 'string' ? getValueByPath(values, rawDataPath) : undefined);

  const dobParsed = parseYmd(rawBirthDate);
  const arrivalBlockedByMissingDob = isArrivalDate && !dobParsed && !config['widget-readonly'];
  const arrivalInfo = isArrivalDate
    ? validateArrivalAgainstDob(rawBirthDate, rawArrivalDate)
    : null;
  const enrolmentInfo = isEnrolmentDate
    ? validateEnrolmentDateAgainstProgramme(rawWidgetValue, selectedProgrammeDates)
    : null;
  const exitInfo = isExitDate
    ? validateExitDateAgainstEnrolment(siblingEnrolmentDate, rawWidgetValue)
    : null;

  useEffect(() => {
    const slot = containerRef.current?.querySelector<HTMLElement>('.flex-1.min-w-0') ?? null;
    setErrorSlot(slot);
  }, []);

  useEffect(() => {
    if (!isArrivalDate || !containerRef.current) return;
    const inputs = containerRef.current.querySelectorAll<HTMLInputElement>('input');
    const buttons = containerRef.current.querySelectorAll<HTMLButtonElement>('button');
    inputs.forEach((el) => {
      el.disabled = arrivalBlockedByMissingDob;
    });
    buttons.forEach((el) => {
      el.disabled = arrivalBlockedByMissingDob;
    });
  }, [isArrivalDate, arrivalBlockedByMissingDob]);

  const checkSegments = () => {
    const root = containerRef.current;
    if (!root) return;
    if (!errorSlot) {
      const slot = root.querySelector<HTMLElement>('.flex-1.min-w-0');
      if (slot) setErrorSlot(slot);
    }
    const ddEl = root.querySelector<HTMLInputElement>('input[placeholder="DD"]');
    const mmEl = root.querySelector<HTMLInputElement>('input[placeholder="MM"]');
    const yyyyEl = root.querySelector<HTMLInputElement>('input[placeholder="YYYY"]');
    const ddVal = ddEl?.value?.trim() || '';
    const mmVal = mmEl?.value?.trim() || '';
    const yyyyVal = yyyyEl?.value?.trim() || '';

    if (ddVal.length > 0) {
      const dd = Number(ddVal);
      if (dd > 31 || (ddVal.length === 2 && dd < 1)) {
        setSegmentError('Day must be between 1 and 31');
        return;
      }
    }
    if (mmVal.length > 0) {
      const mm = Number(mmVal);
      if (mm > 12 || (mmVal.length === 2 && mm < 1)) {
        setSegmentError('Month must be between 1 and 12');
        return;
      }
    }

    const currentYear = todayYmd().year;
    if (yyyyVal.length === 4 && /^\d{4}$/.test(yyyyVal)) {
      const y = Number(yyyyVal);
      if ((isPastOnly || isBirthDate || isArrivalDate) && (y < MIN_VALID_YEAR || y > currentYear)) {
        setSegmentError(`Year must be between ${MIN_VALID_YEAR} and ${currentYear}.`);
        return;
      }
      if (isExpiryDate && (y < MIN_VALID_YEAR || y > MAX_EXPIRY_YEAR)) {
        setSegmentError(`Expiry year must be between ${MIN_VALID_YEAR} and ${MAX_EXPIRY_YEAR}.`);
        return;
      }
      if (!isPastOnly && !isBirthDate && !isArrivalDate && !isExpiryDate && y < MIN_VALID_YEAR) {
        setSegmentError(`Year must be ${MIN_VALID_YEAR} or later.`);
        return;
      }
      if (isBirthDate) {
        const mo = mmVal.length > 0 ? Number(mmVal) : 1;
        const d = ddVal.length > 0 ? Number(ddVal) : 1;
        if (computeCompletedYears({ year: y, month: mo, day: d }, todayYmd()) > MAX_BIRTH_AGE_YEARS) {
          setSegmentError(`Age cannot exceed ${MAX_BIRTH_AGE_YEARS} years. Please provide a valid Date of Birth.`);
          return;
        }
      }
    }

    if (ddVal.length === 2 && mmVal.length === 2 && yyyyVal.length === 4) {
      if (!parseYmd(`${yyyyVal}-${mmVal}-${ddVal}`)) {
        setSegmentError('Please enter a valid calendar date.');
        return;
      }
    }

    if (isBirthDate && dobParsed) {
      if (dobParsed.year < MIN_VALID_YEAR || dobParsed.year > currentYear) {
        setSegmentError(`Year must be between ${MIN_VALID_YEAR} and ${currentYear}.`);
        return;
      }
      if (computeCompletedYears(dobParsed, todayYmd()) > MAX_BIRTH_AGE_YEARS) {
        setSegmentError(`Age cannot exceed ${MAX_BIRTH_AGE_YEARS} years. Please provide a valid Date of Birth.`);
        return;
      }
    }

    if (isArrivalDate && arrivalInfo?.error) {
      setSegmentError(arrivalInfo.error);
      return;
    }

    const parsedValue = parseYmd(rawWidgetValue);
    if (isExpiryDate) {
      if (parsedValue && (parsedValue.year < MIN_VALID_YEAR || parsedValue.year > MAX_EXPIRY_YEAR)) {
        setSegmentError(`Expiry year must be between ${MIN_VALID_YEAR} and ${MAX_EXPIRY_YEAR}.`);
        return;
      }
    } else if (isPastOnly && !isBirthDate && !isArrivalDate && parsedValue) {
      if (parsedValue.year < MIN_VALID_YEAR || parsedValue.year > currentYear) {
        setSegmentError(`Year must be between ${MIN_VALID_YEAR} and ${currentYear}.`);
        return;
      }
    }

    setSegmentError(null);
  };

  useEffect(() => {
    if (!isBirthDate && !isArrivalDate && !isExpiryDate && !isPastOnly && !isEnrolmentDate && !isExitDate) return;
    checkSegments();
  }, [rawBirthDate, rawArrivalDate, rawWidgetValue, selectedProgramme, siblingEnrolmentDate, isBirthDate, isArrivalDate, isExpiryDate, isPastOnly, isEnrolmentDate, isExitDate]);

  const effectiveError =
    segmentError ||
    (isArrivalDate ? arrivalInfo?.error ?? null : null) ||
    (isEnrolmentDate ? enrolmentInfo?.error ?? null : null) ||
    (isExitDate ? exitInfo?.error ?? null : null);
  const helperNode = (
    <>
      {effectiveError && <p className="owt-field-error text-sm mt-1">{effectiveError}</p>}
      {!effectiveError && isArrivalDate && arrivalInfo?.helperText && (
        <p className="text-xs owt-text-muted mt-1">{arrivalInfo.helperText}</p>
      )}
      {!effectiveError && isArrivalDate && arrivalInfo?.warning && (
        <p className="text-xs text-amber-700 mt-1">{arrivalInfo.warning}</p>
      )}
      {!effectiveError && isEnrolmentDate && enrolmentInfo?.helperText && (
        <p className="text-xs owt-text-muted mt-1">{enrolmentInfo.helperText}</p>
      )}
    </>
  );

  return (
    <div
      ref={containerRef}
      onInput={() => setTimeout(checkSegments, 0)}
      onBlur={() => setTimeout(checkSegments, 0)}
    >
      <DateInputWidget config={config} />
      {(effectiveError ||
        (isArrivalDate && (arrivalInfo?.helperText || arrivalInfo?.warning)) ||
        (isEnrolmentDate && enrolmentInfo?.helperText)) &&
        (errorSlot ? createPortal(helperNode, errorSlot) : helperNode)}
    </div>
  );
}

function ValidatedNumberWidget({ config }: { config: BaseWidgetConfig }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [inputError, setInputError] = useState<string | null>(null);
  const [errorSlot, setErrorSlot] = useState<HTMLElement | null>(null);
  const values = useSelector((state: { widget: { values: Record<string, unknown> } }) => state.widget.values);
  const widgetId = config['widget-id'] || '';
  const isUascChildCount =
    widgetId.startsWith('uasc_child_table-dlg-') && widgetId.endsWith('-child_count');
  const statusWidgetId = isUascChildCount
    ? `${widgetId.slice(0, widgetId.lastIndexOf('-') + 1)}unaccompanied_separated_status`
    : '';
  const uascStatus = statusWidgetId
    ? String(values[statusWidgetId] ?? '').trim().toUpperCase()
    : '';
  const isChildCountReadonly = isUascChildCount && uascStatus === 'NO';
  const isInteger = config['widget-data-format']?.numericType === 'integer';
  const minVal = config['widget-data-validation']?.min;

  useEffect(() => {
    const slot = containerRef.current?.querySelector<HTMLElement>('.flex-1.min-w-0') ?? null;
    setErrorSlot(slot);
  }, []);

  useEffect(() => {
    if (!isUascChildCount || !containerRef.current) return;
    const input = containerRef.current.querySelector<HTMLInputElement>('input');
    if (!input) return;
    input.readOnly = isChildCountReadonly;
    input.disabled = isChildCountReadonly;
    if (isChildCountReadonly) {
      setInputError(null);
    }
  }, [isUascChildCount, isChildCountReadonly]);

  const checkNumericInput = (isBlur: boolean) => {
    const root = containerRef.current;
    if (!root) return;
    if (!errorSlot) {
      const slot = root.querySelector<HTMLElement>('.flex-1.min-w-0');
      if (slot) setErrorSlot(slot);
    }
    const input = root.querySelector<HTMLInputElement>('input');
    const raw = input?.value?.trim() || '';
    if (isChildCountReadonly) {
      setInputError(null);
      return;
    }
    if (!raw) {
      if (isBlur) setInputError(null);
      return;
    }
    if (isUascChildCount && !uascStatus) {
      setInputError('Please select a value in Unaccompanied or Separated Child first.');
      return;
    }
    const pattern = isInteger ? /^\d+$/ : /^-?\d+(\.\d+)?$/;
    if (!pattern.test(raw)) {
      setInputError('Only numeric values are allowed');
      return;
    }
    if (minVal !== undefined && Number(raw) < Number(minVal)) {
      setInputError(`Value must be at least ${minVal}`);
      return;
    }
    setInputError(null);
  };

  useEffect(() => {
    if (!isUascChildCount) return;
    checkNumericInput(true);
  }, [uascStatus, isUascChildCount]);

  const errorNode = inputError ? (
    <p className="owt-field-error text-sm mt-1">{inputError}</p>
  ) : null;

  return (
    <div
      ref={containerRef}
      onInput={() => setTimeout(() => checkNumericInput(false), 0)}
      onBlur={() => setTimeout(() => checkNumericInput(true), 0)}
    >
      <NumberInputWidget config={config} />
      {errorNode && (errorSlot ? createPortal(errorNode, errorSlot) : errorNode)}
    </div>
  );
}

function ValidatedFileWidget({ config }: { config: BaseWidgetConfig }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [errorSlot, setErrorSlot] = useState<HTMLElement | null>(null);
  const acceptRaw = config['widget-data-options']?.accept;

  useEffect(() => {
    const slot = containerRef.current?.querySelector<HTMLElement>('.flex-1.min-w-0') ?? null;
    setErrorSlot(slot);
  }, []);

  const allowedExtensions = useMemo(() => {
    if (!acceptRaw || typeof acceptRaw !== 'string') return [];
    return acceptRaw
      .split(',')
      .map((s) => s.trim().toLowerCase())
      .filter((s) => s.startsWith('.'));
  }, [acceptRaw]);

  const handleCaptureChange = (e: React.ChangeEvent<HTMLDivElement>) => {
    const target = e.target as unknown as HTMLInputElement;
    if (!target || target.type !== 'file') return;
    const file = target.files?.[0];
    if (!file) {
      setFileError(null);
      return;
    }
    if (allowedExtensions.length > 0) {
      const dotIdx = file.name.lastIndexOf('.');
      const ext = dotIdx >= 0 ? file.name.slice(dotIdx).toLowerCase() : '';
      if (!ext || !allowedExtensions.includes(ext)) {
        e.stopPropagation();
        e.preventDefault();
        target.value = '';
        if (!errorSlot) {
          const slot = containerRef.current?.querySelector<HTMLElement>('.flex-1.min-w-0') ?? null;
          if (slot) setErrorSlot(slot);
        }
        setFileError(`Invalid file format. Allowed formats: ${allowedExtensions.join(', ')}`);
        return;
      }
    }
    setFileError(null);
  };

  const errorNode = fileError ? (
    <p className="owt-field-error text-sm mt-1">{fileError}</p>
  ) : null;

  return (
    <div ref={containerRef} onChangeCapture={handleCaptureChange}>
      <FileInputWidget config={config} />
      {errorNode && (errorSlot ? createPortal(errorNode, errorSlot) : errorNode)}
    </div>
  );
}

const mutableWidgetTypes = WIDGET_TYPES as unknown as string[];
if (!mutableWidgetTypes.includes('age')) {
  mutableWidgetTypes.push('age');
}
widgetRegistry.register({
  widget: 'age' as never,
  component: AgeWidget as never,
});
widgetRegistry.register({
  widget: 'select',
  component: CustomSelectWidget as never,
});
widgetRegistry.register({
  widget: 'date',
  component: ValidatedDateWidget as never,
});
widgetRegistry.register({
  widget: 'number',
  component: ValidatedNumberWidget as never,
});
widgetRegistry.register({
  widget: 'file',
  component: ValidatedFileWidget as never,
});

type RegistryWidgetProviderProps = ComponentProps<typeof WidgetProvider>;

export function RegistryWidgetProvider({
  t,
  theme,
  dataSourceRequestHandler: handler,
  ...props
}: RegistryWidgetProviderProps) {
  const translations = useTranslations();
  const { config } = useRuntimeConfig();
  const brandingTheme = useMemo(
    () => brandingToWidgetTheme(config.branding),
    [config.branding],
  );

  useEffect(() => {
    const handleDatePickerAutoCommit = (event: MouseEvent) => {
      const target = event.target as HTMLElement | null;
      if (!target) return;
      const dayOrClearBtn = target.closest<HTMLButtonElement>(
        'button.owt-date-day:not(:disabled), button.owt-date-action.mr-auto',
      );
      if (!dayOrClearBtn) return;
      const popup = dayOrClearBtn.closest<HTMLElement>('.owt-shadow-lg');
      if (!popup) return;
      setTimeout(() => {
        if (!popup.isConnected) return;
        const actions = popup.querySelectorAll<HTMLButtonElement>('button.owt-date-action');
        const okBtn = actions[actions.length - 1];
        if (okBtn && okBtn !== dayOrClearBtn) {
          okBtn.click();
        }
      }, 30);
    };
    document.addEventListener('click', handleDatePickerAutoCommit, true);
    return () => document.removeEventListener('click', handleDatePickerAutoCommit, true);
  }, []);

  return (
    <WidgetProvider
      {...props}
      t={t ?? translations}
      theme={theme ?? brandingTheme}
      dataSourceRequestHandler={handler ?? dataSourceRequestHandler}
    />
  );
}
