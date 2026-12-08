'use client';

import { useMemo, type ComponentProps } from 'react';
import {
  WidgetProvider,
  WIDGET_TYPES,
  getValueByPath,
  owtFieldInputClass,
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

const mutableWidgetTypes = WIDGET_TYPES as unknown as string[];
if (!mutableWidgetTypes.includes('age')) {
  mutableWidgetTypes.push('age');
}
widgetRegistry.register({
  widget: 'age' as never,
  component: AgeWidget as never,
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
