'use client';

import { useCallback, useMemo, useState, useEffect } from 'react';
import { useTranslations } from 'next-intl';
import Image from 'next/image';
import { motion } from 'framer-motion';
import { toast } from 'react-toastify';
import {
  createWidgetStore,
  getValueByPath,
  shouldShowWidget,
} from '@openg2p/registry-widgets';
import type { SectionChanges, SectionsFormHandle } from '@openg2p/registry-widgets';
import { IntakeFormSection } from '../types/intake-form';
import FormDetailsCard from './FormDetailsCard';
import { useIntakeDeduplication } from '../hooks/useIntakeDeduplication';
import DeduplicationCardForIntake from './DeduplicationCardForIntake';
import IntakeFormSections from './IntakeFormSections';
import IntakeFormDeduplicationTabs from './IntakeFormDeduplicationTabs';
import {
  MAX_BIRTH_AGE_YEARS,
  MAX_EXPIRY_YEAR,
  MIN_VALID_YEAR,
  type ProgrammeDates,
  computeCompletedYears,
  parseYmd,
  todayYmd,
  validateArrivalAgainstDob,
  validateEnrolmentDateAgainstProgramme,
  validateExitDateAgainstEnrolment,
} from '../../../shared/utils/refugeeDateValidation';

export type SectionStatus = 'Saved' | null;

const REFUGEE_REG_ID = 'a0000000-0000-0000-0000-000000000002';
const ID_DOC_REG_ID = 'a0000000-0000-0000-0000-000000000003';
const SPECIFIC_NEEDS_REG_ID = 'a0000000-0000-0000-0000-000000000005';
const PROGRAMME_REG_ID = 'a0000000-0000-0000-0000-000000000010';
const UASC_REG_ID = 'a0000000-0000-0000-0000-000000000011';
const UASC_SECTION_ID = 'refugee_protection_uasc';
const PERSONAL_INFO_SECTION_ID = 'refugee_personal_info';
const HOUSEHOLD_SECTION_ID = 'refugee_household';
const IDENTITY_DOCS_SECTION_ID = 'refugee_identity_documents';
const LEGAL_STATUS_SECTION_ID = 'refugee_legal_status';
const SPECIFIC_NEEDS_SECTION_ID = 'refugee_specific_needs';
const TARGETING_SECTION_ID = 'refugee_targeting';
const CONSENT_SECTION_ID = 'refugee_consent';

function isBirthDateOverAgeLimit(rawDob: unknown): boolean {
  const dob = parseYmd(rawDob);
  if (!dob) return false;
  return computeCompletedYears(dob, todayYmd()) > MAX_BIRTH_AGE_YEARS;
}

function readField(
  values: Record<string, unknown>,
  schemaData: Record<string, Record<string, unknown>>,
  field: string,
): unknown {
  if (values[field] !== undefined) return values[field];
  const byPath = getValueByPath(values, `${REFUGEE_REG_ID}.${field}`);
  if (byPath !== undefined) return byPath;
  return schemaData?.[REFUGEE_REG_ID]?.[field];
}

function getActiveUascRows(
  sectionChanges: SectionChanges | undefined,
  values: Record<string, unknown>,
  schemaData: Record<string, Record<string, unknown>>,
): Array<Record<string, unknown>> {
  const fromChanges = (sectionChanges as { records?: Array<Record<string, unknown>> } | undefined)?.records;
  const raw =
    fromChanges ??
    (getValueByPath(values, `${UASC_REG_ID}.records`) as Array<Record<string, unknown>> | undefined) ??
    (values['uasc_child_table'] as Array<Record<string, unknown>> | undefined) ??
    (schemaData?.[UASC_REG_ID]?.records as Array<Record<string, unknown>> | undefined) ??
    [];
  if (!Array.isArray(raw)) return [];
  return raw.filter((row) => row && row.edit_action !== 'DELETE');
}

function lockSectionWidgets(panels: any[] | undefined, locked: boolean): any[] | undefined {
  if (!Array.isArray(panels)) return panels;
  return panels.map((panel) => ({
    ...panel,
    panels: lockSectionWidgets(panel.panels, locked),
    widgets: Array.isArray(panel.widgets)
      ? panel.widgets.map((w: any) => ({
          ...w,
          'widget-readonly': locked ? true : false,
          ...(w.widget === 'dialog-table'
            ? {
                'widget-data-operations': locked
                  ? { add: false, edit: false, remove: false }
                  : { add: true, edit: true, remove: true },
              }
            : {}),
        }))
      : panel.widgets,
  }));
}

export interface AccordionFormsProps {
  formDetailsCard?: boolean;
  sections: IntakeFormSection[];
  form_description?: string;
  schemaData?: any;
  onAction?: (sectionChanges?: SectionChanges, type?: 'submit' | 'save', section?: IntakeFormSection) => Promise<boolean>;
  onCancel?: () => void;
  showActions?: boolean;
  submissionId?: string;
  formRegisterId?: string;
  registerType?: string;
}

export default function MultiSectionAccordionForms({
  formDetailsCard = false,
  sections,
  form_description,
  schemaData = {},
  onAction,
  onCancel,
  showActions = true,
  submissionId,
  formRegisterId,
}: AccordionFormsProps) {
  const t = useTranslations();
  const widgetStore = useMemo(() => createWidgetStore(), []);

  const [formHandle, setFormHandle] = useState<SectionsFormHandle | null>(null);
  const [savedSections, setSavedSections] = useState<string[]>([]);
  const [widgetValues, setWidgetValues] = useState<Record<string, unknown>>({});
  const [activeTab, setActiveTab] = useState<
    'intake_forms' | 'intake_possible_duplicates' | 'register_possible_duplicates'
  >('intake_forms');
  const [showFormDetails, setShowFormDetails] = useState(false);

  useEffect(() => {
    const syncValues = () => {
      const next = widgetStore.getState().widget.values;
      setWidgetValues((prev) => (prev === next ? prev : next));
    };
    syncValues();
    return widgetStore.subscribe(syncValues);
  }, [widgetStore]);

  const { results: intakeResults, loading: intakeLoading } = useIntakeDeduplication(
    submissionId || '',
    'intake-form',
  );
  const { results: regResults, loading: regLoading } = useIntakeDeduplication(
    submissionId || '',
    'register',
  );

  const visibleSections = useMemo(
    () =>
      sections.filter((section) =>
        shouldShowWidget(section.section_ui_schema?.['section-data-options'], widgetValues),
      ),
    [sections, widgetValues],
  );

  const hasHousehold = readField(widgetValues, schemaData, 'has_household');
  const childrenUnder18Raw = readField(widgetValues, schemaData, 'number_of_children_under_18');
  const childrenUnder18 =
    childrenUnder18Raw === null || childrenUnder18Raw === undefined || childrenUnder18Raw === ''
      ? 0
      : Number(childrenUnder18Raw);
  const uascAllowed = hasHousehold === true && Number.isFinite(childrenUnder18) && childrenUnder18 > 0;

  useEffect(() => {
    if (schemaData) {
      const alreadySaved = visibleSections
        .filter((s) => schemaData[s.section_register_id] || submissionId)
        .map((s) => s.section_id);
      setSavedSections((prev) => Array.from(new Set([...prev, ...alreadySaved])));
    }
  }, [schemaData, visibleSections, submissionId]);

  const allSectionsSaved = useMemo(() => {
    return visibleSections.every(
      (section) =>
        savedSections.includes(section.section_id) ||
        !!schemaData[section.section_register_id],
    );
  }, [visibleSections, savedSections, schemaData]);

  const sectionsConfig = useMemo(
    () =>
      visibleSections.map((section) => {
        const ui = section.section_ui_schema;
        if (ui?.['section-id'] === UASC_SECTION_ID) {
          return {
            ...ui,
            'section-editable': uascAllowed,
            panels: lockSectionWidgets(ui.panels, !uascAllowed),
          };
        }
        return { ...ui };
      }),
    [visibleSections, uascAllowed],
  );

  const intakeFormDescription = useMemo(
    () => (form_description ? (t.has(form_description) ? t(form_description) : form_description) : undefined),
    [form_description, t],
  );

  const validateUascCounts = useCallback(
    (sectionChanges?: SectionChanges, askConfirm = false) => {
      const activeRows = getActiveUascRows(sectionChanges, widgetValues, schemaData);
      if (!uascAllowed && activeRows.length > 0) {
        toast.error(
          'Unaccompanied or Separated Child entries are only allowed when Part of a household? is Yes and Number of Children Under 18 is greater than 0.',
        );
        return false;
      }
      let totalUasc = 0;
      let hasUascPositive = false;
      for (const row of activeRows) {
        const status = String(row.unaccompanied_separated_status || '').trim().toUpperCase();
        const hasCount =
          row.child_count !== null &&
          row.child_count !== undefined &&
          String(row.child_count).trim() !== '';
        if (!status && hasCount) {
          toast.error(
            'Please select a value in Unaccompanied or Separated Child before entering Child Count.',
          );
          return false;
        }
        if (status === 'NO') {
          continue;
        }
        hasUascPositive = true;
        const count = Number(row.child_count);
        if (!Number.isInteger(count) || count < 1) {
          toast.error('Child Count must be a positive whole number.');
          return false;
        }
        totalUasc += count;
      }
      if (uascAllowed && totalUasc > childrenUnder18) {
        toast.error(
          `Total Unaccompanied or Separated child count (${totalUasc}) must be less than or equal to Number of Children Under 18 (${childrenUnder18}).`,
        );
        return false;
      }
      if (askConfirm && hasUascPositive) {
        const rawDob = readField(widgetValues, schemaData, 'birth_date');
        const rawArrival = readField(widgetValues, schemaData, 'arrival_date');
        const arrivalCheck = validateArrivalAgainstDob(rawDob, rawArrival);
        const adultByAge = arrivalCheck.currentAgeYears !== null && arrivalCheck.currentAgeYears >= 18;
        const adultAtArrival =
          arrivalCheck.ageAtArrivalYears !== null && arrivalCheck.ageAtArrivalYears >= 18;
        if (adultByAge || adultAtArrival) {
          const ok = window.confirm(
            'Current age or age at arrival is 18 or above for an Unaccompanied or Separated Child entry. Do you want to continue?',
          );
          if (!ok) return false;
        }
      }
      return true;
    },
    [uascAllowed, childrenUnder18, widgetValues, schemaData],
  );

  const validateIdentityDocuments = useCallback(
    (sectionChanges?: SectionChanges) => {
      const fromChanges = (sectionChanges as { records?: Array<Record<string, unknown>> } | undefined)?.records;
      const raw =
        fromChanges ??
        (getValueByPath(widgetValues, `${ID_DOC_REG_ID}.records`) as Array<Record<string, unknown>> | undefined) ??
        (widgetValues['identity_document_table'] as Array<Record<string, unknown>> | undefined) ??
        (schemaData?.[ID_DOC_REG_ID]?.records as Array<Record<string, unknown>> | undefined) ??
        [];
      if (!Array.isArray(raw)) return true;
      const currentYear = todayYmd().year;
      for (const row of raw) {
        if (!row || row.edit_action === 'DELETE') continue;
        const issue = parseYmd(row.issue_date);
        if (issue && (issue.year < MIN_VALID_YEAR || issue.year > currentYear)) {
          toast.error(`Issue Date year must be between ${MIN_VALID_YEAR} and ${currentYear}.`);
          return false;
        }
        const expiry = parseYmd(row.expiry_date);
        if (expiry && (expiry.year < MIN_VALID_YEAR || expiry.year > MAX_EXPIRY_YEAR)) {
          toast.error(`Expiry year must be between ${MIN_VALID_YEAR} and ${MAX_EXPIRY_YEAR}.`);
          return false;
        }
      }
      return true;
    },
    [widgetValues, schemaData],
  );

  const validatePersonalInfo = useCallback(
    (sectionChanges?: SectionChanges, askConfirm = false) => {
      const changes = sectionChanges as {
        birth_date?: unknown;
        arrival_date?: unknown;
        place_of_birth?: unknown;
      } | undefined;
      const rawDob =
        changes?.birth_date !== undefined
          ? changes.birth_date
          : readField(widgetValues, schemaData, 'birth_date');
      const dob = parseYmd(rawDob);
      const currentYear = todayYmd().year;
      if (dob && (dob.year < MIN_VALID_YEAR || dob.year > currentYear)) {
        toast.error(`Date of Birth year must be between ${MIN_VALID_YEAR} and ${currentYear}.`);
        return false;
      }
      if (isBirthDateOverAgeLimit(rawDob)) {
        toast.error(`Age cannot exceed ${MAX_BIRTH_AGE_YEARS} years. Please provide a valid Date of Birth.`);
        return false;
      }
      const rawArrival =
        changes?.arrival_date !== undefined
          ? changes.arrival_date
          : readField(widgetValues, schemaData, 'arrival_date');
      const arrivalResult = validateArrivalAgainstDob(rawDob, rawArrival);
      if (arrivalResult.error) {
        toast.error(arrivalResult.error);
        return false;
      }
      const rawPlace =
        changes?.place_of_birth !== undefined
          ? changes.place_of_birth
          : readField(widgetValues, schemaData, 'place_of_birth');
      if (rawPlace !== null && rawPlace !== undefined && String(rawPlace).trim() !== '') {
        const placeStr = String(rawPlace).trim();
        if (!/[A-Za-z]/.test(placeStr)) {
          toast.error('Place of Birth must contain letters and cannot be numeric only.');
          return false;
        }
      }
      if (askConfirm && arrivalResult.warning) {
        const ok = window.confirm(`${arrivalResult.warning} Do you want to continue?`);
        if (!ok) return false;
      }
      return true;
    },
    [widgetValues, schemaData],
  );

  const [pbmsProgramDates, setPbmsProgramDates] = useState<Record<string, ProgrammeDates>>({});

  useEffect(() => {
    let active = true;
    fetch('/api/pbms/programs', { cache: 'no-store' })
      .then((res) => (res.ok ? res.json() : { programs: [] }))
      .then((data) => {
        if (!active) return;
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
        setPbmsProgramDates(map);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const validateHouseholdCounts = useCallback(
    (sectionChanges?: SectionChanges) => {
      const changes = sectionChanges as Record<string, unknown> | undefined;
      const readHh = (field: string) =>
        changes?.[field] !== undefined ? changes[field] : readField(widgetValues, schemaData, field);
      if (readHh('has_household') !== true) return true;
      const size = Number(readHh('household_size') ?? 0);
      if (!Number.isFinite(size) || size <= 0) return true;
      const males = Number(readHh('number_of_males') || 0);
      const females = Number(readHh('number_of_females') || 0);
      const children = Number(readHh('number_of_children_under_18') || 0);
      if (males + females + children !== size) {
        const total = males + females + children;
        toast.error(
          `Total of Males (${males}) + Females (${females}) + Children Under 18 (${children}) = ${total}, which must equal Household Size (${size}).`,
        );
        return false;
      }
      return true;
    },
    [widgetValues, schemaData],
  );

  const validateOtherSectionDates = useCallback(
    (sectionId?: string, sectionChanges?: SectionChanges) => {
      const currentYear = todayYmd().year;
      const changes = sectionChanges as Record<string, unknown> | undefined;
      const checkPastDate = (rawVal: unknown, label: string) => {
        const parsed = parseYmd(rawVal);
        if (parsed && (parsed.year < MIN_VALID_YEAR || parsed.year > currentYear)) {
          toast.error(`${label} year must be between ${MIN_VALID_YEAR} and ${currentYear}.`);
          return false;
        }
        return true;
      };

      if (!sectionId || sectionId === LEGAL_STATUS_SECTION_ID) {
        const val =
          changes?.rsd_application_date !== undefined
            ? changes.rsd_application_date
            : readField(widgetValues, schemaData, 'rsd_application_date');
        if (!checkPastDate(val, 'RSD Application Date')) return false;
      }

      if (!sectionId || sectionId === CONSENT_SECTION_ID) {
        const val =
          changes?.informed_consent_date !== undefined
            ? changes.informed_consent_date
            : readField(widgetValues, schemaData, 'informed_consent_date');
        if (!checkPastDate(val, 'Informed Consent Date')) return false;
      }

      if (!sectionId || sectionId === SPECIFIC_NEEDS_SECTION_ID) {
        const fromChanges = (sectionChanges as { records?: Array<Record<string, unknown>> } | undefined)?.records;
        const rows =
          fromChanges ??
          (getValueByPath(widgetValues, `${SPECIFIC_NEEDS_REG_ID}.records`) as Array<Record<string, unknown>> | undefined) ??
          (widgetValues['specific_needs_table'] as Array<Record<string, unknown>> | undefined) ??
          (schemaData?.[SPECIFIC_NEEDS_REG_ID]?.records as Array<Record<string, unknown>> | undefined) ??
          [];
        if (Array.isArray(rows)) {
          for (const row of rows) {
            if (!row || row.edit_action === 'DELETE') continue;
            if (!checkPastDate(row.date_identified, 'Date Identified')) return false;
          }
        }
      }

      if (!sectionId || sectionId === TARGETING_SECTION_ID) {
        const fromChanges = (sectionChanges as { records?: Array<Record<string, unknown>> } | undefined)?.records;
        const rows =
          fromChanges ??
          (getValueByPath(widgetValues, `${PROGRAMME_REG_ID}.records`) as Array<Record<string, unknown>> | undefined) ??
          (widgetValues['programme_enrolment_table'] as Array<Record<string, unknown>> | undefined) ??
          (schemaData?.[PROGRAMME_REG_ID]?.records as Array<Record<string, unknown>> | undefined) ??
          [];
        if (Array.isArray(rows)) {
          for (const row of rows) {
            if (!row || row.edit_action === 'DELETE') continue;
            if (!checkPastDate(row.enrolment_date, 'Enrolment Date')) return false;
            const progKey = String(row.programme ?? '').trim().toLowerCase();
            const progDates = progKey ? pbmsProgramDates[progKey] ?? null : null;
            if (progDates?.status && progDates.status !== 'ACTIVE') {
              toast.error(`Programme '${row.programme}' is not active and cannot be selected.`);
              return false;
            }
            const enrolCheck = validateEnrolmentDateAgainstProgramme(row.enrolment_date, progDates);
            if (enrolCheck.error) {
              toast.error(enrolCheck.error);
              return false;
            }
            const exitCheck = validateExitDateAgainstEnrolment(row.enrolment_date, row.exit_date);
            if (exitCheck.error) {
              toast.error(exitCheck.error);
              return false;
            }
          }
        }
      }

      return true;
    },
    [widgetValues, schemaData, pbmsProgramDates],
  );

  const validateConsent = useCallback(
    (sectionChanges?: SectionChanges) => {
      const changes = sectionChanges as Record<string, unknown> | undefined;
      const consentGiven =
        changes?.informed_consent_given !== undefined
          ? changes.informed_consent_given
          : readField(widgetValues, schemaData, 'informed_consent_given');
      if (consentGiven !== true) return true;
      const docVal =
        changes?.consent_document_id !== undefined
          ? changes.consent_document_id
          : readField(widgetValues, schemaData, 'consent_document_id');
      const isEmpty =
        docVal === null ||
        docVal === undefined ||
        (typeof docVal === 'string' && docVal.trim() === '');
      if (isEmpty) {
        toast.error('Consent Document is required when Informed Consent Given is Yes.');
        return false;
      }
      return true;
    },
    [widgetValues, schemaData],
  );

  const handleSectionSave = useCallback(
    async (sectionChanges: SectionChanges) => {
      if (sectionChanges.section_id === PERSONAL_INFO_SECTION_ID && !validatePersonalInfo(sectionChanges, true)) {
        throw new Error('Personal identity validation failed');
      }
      if (sectionChanges.section_id === HOUSEHOLD_SECTION_ID && !validateHouseholdCounts(sectionChanges)) {
        throw new Error('Household count validation failed');
      }
      if (sectionChanges.section_id === IDENTITY_DOCS_SECTION_ID && !validateIdentityDocuments(sectionChanges)) {
        throw new Error('Identity documents validation failed');
      }
      if (sectionChanges.section_id === UASC_SECTION_ID && !validateUascCounts(sectionChanges, true)) {
        throw new Error('UASC count validation failed');
      }
      if (sectionChanges.section_id === CONSENT_SECTION_ID && !validateConsent(sectionChanges)) {
        throw new Error('Consent validation failed');
      }
      if (!validateOtherSectionDates(sectionChanges.section_id, sectionChanges)) {
        throw new Error('Section date validation failed');
      }
      const section = sections.find(
        (s) => s?.section_ui_schema?.['section-id'] === sectionChanges.section_id,
      );
      const success = await onAction?.(sectionChanges, 'save', section);
      if (success) {
        if (section && !savedSections.includes(section.section_id)) {
          setSavedSections((prev) => [...prev, section.section_id]);
        }
      } else {
        throw new Error('Section save failed');
      }
    },
    [sections, onAction, savedSections, validatePersonalInfo, validateHouseholdCounts, validateIdentityDocuments, validateUascCounts, validateConsent, validateOtherSectionDates],
  );

  const handleSubmit = async () => {
    if (!formHandle) {
      return;
    }

    if (formHandle.hasUnsavedChanges()) {
      toast.warn(t('save_modified_sections_before_submit'));
      return;
    }
    if (!validatePersonalInfo()) {
      return;
    }
    if (!validateHouseholdCounts()) {
      return;
    }
    if (!validateIdentityDocuments()) {
      return;
    }
    if (!validateUascCounts()) {
      return;
    }
    if (!validateConsent()) {
      return;
    }
    if (!validateOtherSectionDates()) {
      return;
    }
    const isValid = await formHandle.validate();
    if (!isValid) {
      toast.warn(t('fill_required_fields'));
      return;
    }
    onAction?.(undefined, 'submit');
  };

  const handleCancel = () => {
    onCancel?.();
    window.location.reload();
  };

  return (
    <div className="mx-auto pt-0 pb-6 flex flex-col">
      {submissionId && !showActions && (
        <IntakeFormDeduplicationTabs
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          intakeResultsCount={intakeResults.length}
          regResultsCount={regResults.length}
          t={t}
        />
      )}

      {activeTab === 'intake_forms' && (
        <div>
          <div
            className={`flex flex-col items-stretch gap-4 lg:flex-row lg:items-start ${formDetailsCard ? 'lg:-mr-7.5 lg:gap-0' : ''}`}
          >
            {formDetailsCard && (
              <div className="order-first w-full lg:hidden">
                {showFormDetails ? (
                  <FormDetailsCard
                    description={intakeFormDescription}
                    onClose={() => setShowFormDetails(false)}
                    flushRight={false}
                  />
                ) : (
                  <button
                    type="button"
                    onClick={() => setShowFormDetails(true)}
                    className="flex h-[72px] w-full items-center justify-center rounded-[10px] bg-secondary-second focus:outline-none"
                    aria-label={t('form_details')}
                  >
                    <span className="flex h-[34px] w-[34px] items-center justify-center rounded-full bg-primary-second/100">
                      <Image
                        src="/images/config/double_right_arrow.png"
                        alt=""
                        width={16}
                        height={16}
                        className="h-4 w-4 rotate-180"
                      />
                    </span>
                  </button>
                )}
              </div>
            )}

            <div className={`min-w-0 flex-1 ${formDetailsCard ? 'lg:pr-4' : ''}`}>
              <IntakeFormSections
                sectionsConfig={sectionsConfig}
                schemaData={schemaData}
                showActions={showActions}
                onSectionSave={handleSectionSave}
                onFormReady={(handle: SectionsFormHandle) => setFormHandle(handle)}
                onCancel={handleCancel}
                onSubmit={handleSubmit}
                isSubmitDisabled={formHandle === null || !allSectionsSaved}
                widgetStore={widgetStore}
                submissionId={submissionId}
                formRegisterId={formRegisterId}
              />
            </div>

            {formDetailsCard && (
              <motion.div
                className="relative hidden shrink-0 self-start overflow-hidden lg:block"
                initial={false}
                animate={{
                  width: showFormDetails ? 350 : 72,
                }}
                transition={{ type: 'spring', mass: 1, stiffness: 80, damping: 20 }}
                style={{ minHeight: 72 }}
              >
                <motion.div
                  className={`top-0 right-0 w-[350px] ${showFormDetails ? 'relative pointer-events-auto' : 'absolute pointer-events-none'}`}
                  initial={false}
                  animate={{
                    opacity: showFormDetails ? 1 : 0,
                  }}
                  transition={{ duration: 0.2 }}
                >
                  <FormDetailsCard
                    description={intakeFormDescription}
                    onClose={() => setShowFormDetails(false)}
                  />
                </motion.div>
                <motion.div
                  className={`absolute top-0 right-0 ${showFormDetails ? 'pointer-events-none' : 'pointer-events-auto'}`}
                  initial={false}
                  animate={{
                    opacity: showFormDetails ? 0 : 1,
                  }}
                  transition={{ duration: 0.2 }}
                >
                  <button
                    type="button"
                    onClick={() => setShowFormDetails(true)}
                    className="w-[72px] h-[72px] bg-secondary-second  rounded-l-[10px] rounded-r-none flex items-center justify-center focus:outline-none isolate"
                    aria-label={t('form_details')}
                  >
                    <span className="w-[34px] h-[34px] rounded-full bg-primary-second/100 flex items-center justify-center">
                      <Image
                        src="/images/config/double_right_arrow.png"
                        alt=""
                        width={16}
                        height={16}
                        className="rotate-180"
                      />
                    </span>
                  </button>
                </motion.div>
              </motion.div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'intake_possible_duplicates' && (
        <div>
          <DeduplicationCardForIntake
            results={intakeResults}
            loading={intakeLoading}
            type="intake-form"
            t={t}
          />
        </div>
      )}

      {activeTab === 'register_possible_duplicates' && (
        <div>
          <DeduplicationCardForIntake
            results={regResults}
            loading={regLoading}
            type="register"
            t={t}
          />
        </div>
      )}
    </div>
  );
}
