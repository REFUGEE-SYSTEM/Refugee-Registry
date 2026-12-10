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

export type SectionStatus = 'Saved' | null;

const REFUGEE_REG_ID = 'a0000000-0000-0000-0000-000000000002';
const UASC_REG_ID = 'a0000000-0000-0000-0000-000000000011';
const UASC_SECTION_ID = 'refugee_protection_uasc';
const PERSONAL_INFO_SECTION_ID = 'refugee_personal_info';
const MAX_BIRTH_AGE_YEARS = 120;

function isBirthDateOverAgeLimit(rawDob: unknown): boolean {
  if (!rawDob) return false;
  const m = String(rawDob).match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return false;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  const now = new Date();
  let age = now.getFullYear() - y;
  if (now.getMonth() + 1 < mo || (now.getMonth() + 1 === mo && now.getDate() < d)) {
    age--;
  }
  return age > MAX_BIRTH_AGE_YEARS;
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
    (sectionChanges?: SectionChanges) => {
      const activeRows = getActiveUascRows(sectionChanges, widgetValues, schemaData);
      if (!uascAllowed && activeRows.length > 0) {
        toast.error(
          'Unaccompanied or Separated Child entries are only allowed when Part of a household? is Yes and Number of Children Under 18 is greater than 0.',
        );
        return false;
      }
      for (const row of activeRows) {
        const count = Number(row.child_count);
        if (!Number.isInteger(count) || count < 1) {
          toast.error('Child Count must be a positive whole number.');
          return false;
        }
      }
      const totalUasc = activeRows.reduce((sum, row) => sum + Number(row.child_count || 0), 0);
      if (uascAllowed && totalUasc > childrenUnder18) {
        toast.error(
          `Total Unaccompanied or Separated child count (${totalUasc}) must be less than or equal to Number of Children Under 18 (${childrenUnder18}).`,
        );
        return false;
      }
      return true;
    },
    [uascAllowed, childrenUnder18, widgetValues, schemaData],
  );

  const validateBirthAge = useCallback(
    (sectionChanges?: SectionChanges) => {
      const fromChanges = (sectionChanges as { birth_date?: unknown } | undefined)?.birth_date;
      const rawDob = fromChanges !== undefined ? fromChanges : readField(widgetValues, schemaData, 'birth_date');
      if (isBirthDateOverAgeLimit(rawDob)) {
        toast.error(`Age cannot exceed ${MAX_BIRTH_AGE_YEARS} years. Please provide a valid Date of Birth.`);
        return false;
      }
      return true;
    },
    [widgetValues, schemaData],
  );

  const handleSectionSave = useCallback(
    async (sectionChanges: SectionChanges) => {
      if (sectionChanges.section_id === PERSONAL_INFO_SECTION_ID && !validateBirthAge(sectionChanges)) {
        throw new Error('Birth date age limit exceeded');
      }
      if (sectionChanges.section_id === UASC_SECTION_ID && !validateUascCounts(sectionChanges)) {
        throw new Error('UASC count validation failed');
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
    [sections, onAction, savedSections, validateBirthAge, validateUascCounts],
  );

  const handleSubmit = async () => {
    if (!formHandle) {
      return;
    }

    if (formHandle.hasUnsavedChanges()) {
      toast.warn(t('save_modified_sections_before_submit'));
      return;
    }
    if (!validateBirthAge()) {
      return;
    }
    if (!validateUascCounts()) {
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
