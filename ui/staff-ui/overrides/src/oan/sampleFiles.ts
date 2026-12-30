export type SampleFile = { href: string; fileName: string };

const SAMPLE_FILES: Record<string, string> = {
    file_import_to_refugee_intake: 'refugee_intake_import_template.csv',
};

export function sampleFileFor(dataModelId: unknown): SampleFile | null {
    const fileName = typeof dataModelId === 'string' ? SAMPLE_FILES[dataModelId] : undefined;
    return fileName ? { href: `/import-templates/${fileName}`, fileName } : null;
}

type Translations = ((key: string) => string) & { has?: (key: string) => boolean };

export function sampleFileLabel(translations: Translations): string {
    try {
        if (translations.has?.('download_sample_file')) return translations('download_sample_file');
    } catch {
        // Fall through to English.
    }
    return 'Download sample file';
}
