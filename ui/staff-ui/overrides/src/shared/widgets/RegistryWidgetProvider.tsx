'use client';

import { useMemo, type ComponentProps } from 'react';
import {
  SelectWidget,
  WidgetProvider,
  WIDGET_TYPES,
  getValueByPath,
  owtFieldInputClass,
  useBaseWidget,
  useWidgetContext,
  widgetRegistry,
  type BaseWidgetConfig,
} from '@openg2p/registry-widgets';
import { useTranslations } from 'next-intl';
import { useSelector } from 'react-redux';
import { useRuntimeConfig } from '@/context/RuntimeConfigContext';
import { dataSourceRequestHandler } from '@/shared/services';
import { brandingToWidgetTheme } from './brandingToWidgetTheme';

type AgeWidgetConfig = BaseWidgetConfig & {
  'widget-age-source'?: { id?: string; path?: string };
};

type CustomSelectConfig = BaseWidgetConfig & {
  'widget-placeholder'?: string;
  'widget-data-tooltip'?: string;
};

const PROGRAMME_RECORDS_PATH = 'a0000000-0000-0000-0000-000000000010.records';

function computeAgeFromDob(raw: unknown): string {
  if (!raw) return '';
  const m = String(raw).match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return '';
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  const now = new Date();
  let age = now.getFullYear() - y;
  if (now.getMonth() + 1 < mo || (now.getMonth() + 1 === mo && now.getDate() < d)) {
    age--;
  }
  return age < 0 ? '' : String(age);
}

function AgeWidget({ config }: { config: AgeWidgetConfig }) {
  const { t } = useWidgetContext();
  const values = useSelector((state: { widget: { values: Record<string, unknown> } }) => state.widget.values);
  const source = config['widget-age-source'] || {};

  let rawDob = source.id ? values[source.id] : undefined;
  if ((rawDob === null || rawDob === undefined || rawDob === '') && source.path) {
    rawDob = getValueByPath(values, source.path);
  }
  const ageText = computeAgeFromDob(rawDob);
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

function FilteredProgrammeSelectWidget({ config }: { config: CustomSelectConfig }) {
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

  const options = dataSourceOptions.filter((opt) => !excludedProgrammes.has(String(opt.value)));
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
                return;
              }
              const selectedOption = options.find((opt) => String(opt.value) === rawValue);
              onChange(selectedOption ? selectedOption.value : rawValue);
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
  const widgetId = config['widget-id'] || '';
  if (widgetId.startsWith('programme_enrolment_table-dlg-') && widgetId.endsWith('-programme')) {
    return <FilteredProgrammeSelectWidget config={config} />;
  }
  return <SelectWidget config={config} />;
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

  return (
    <WidgetProvider
      {...props}
      t={t ?? translations}
      theme={theme ?? brandingTheme}
      dataSourceRequestHandler={handler ?? dataSourceRequestHandler}
    />
  );
}
