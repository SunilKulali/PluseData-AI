/**
 * File Validation Utility
 * Validates files before processing
 */

const VALIDATORS = {
  csv: (file) => {
    if (file.size > 100 * 1024 * 1024) return { valid: false, error: "File exceeds 100MB limit" };
    if (!file.name.endsWith('.csv')) return { valid: false, error: "Invalid CSV file" };
    return { valid: true, type: 'csv', format: 'CSV (Comma-Separated Values)' };
  },
  
  xlsx: (file) => {
    if (file.size > 100 * 1024 * 1024) return { valid: false, error: "File exceeds 100MB limit" };
    if (!file.name.match(/\.(xlsx|xls)$/i)) return { valid: false, error: "Invalid Excel file" };
    return { valid: true, type: 'excel', format: 'Excel Spreadsheet' };
  },
  
  json: (file) => {
    if (file.size > 100 * 1024 * 1024) return { valid: false, error: "File exceeds 100MB limit" };
    if (!file.name.endsWith('.json')) return { valid: false, error: "Invalid JSON file" };
    return { valid: true, type: 'json', format: 'JSON (JavaScript Object Notation)' };
  },

  txt: (file) => {
    if (file.size > 100 * 1024 * 1024) return { valid: false, error: "File exceeds 100MB limit" };
    if (!file.name.endsWith('.txt')) return { valid: false, error: "Invalid TXT file" };
    return { valid: true, type: 'text', format: 'Plain Text' };
  },

  pdf: (file) => {
    if (file.size > 50 * 1024 * 1024) return { valid: false, error: "PDF exceeds 50MB limit" };
    if (!file.name.endsWith('.pdf')) return { valid: false, error: "Invalid PDF file" };
    return { valid: true, type: 'pdf', format: 'PDF Document' };
  },

  docx: (file) => {
    if (file.size > 50 * 1024 * 1024) return { valid: false, error: "File exceeds 50MB limit" };
    if (!file.name.match(/\.(docx|doc)$/i)) return { valid: false, error: "Invalid Word document" };
    return { valid: true, type: 'word', format: 'Word Document' };
  },
};

export const validateFile = (file, acceptTypes) => {
  if (!file) return { valid: false, error: "No file selected" };

  const types = acceptTypes.split(',').map(t => t.trim().split('/')[1] || t.trim().replace('.', ''));
  
  for (const ext of types) {
    if (file.type.includes(ext) || file.name.endsWith(`.${ext}`)) {
      const validator = VALIDATORS[ext];
      if (validator) return validator(file);
    }
  }

  // Try extension-based validation
  const ext = file.name.split('.').pop().toLowerCase();
  const validator = VALIDATORS[ext];
  if (validator) return validator(file);

  return { valid: false, error: `Unsupported file type: .${ext}` };
};

export const getFileInfo = (file) => {
  const sizeInKB = (file.size / 1024).toFixed(2);
  const sizeMB = sizeInKB > 1024 ? (sizeInKB / 1024).toFixed(2) + " MB" : sizeInKB + " KB";
  
  return {
    name: file.name,
    size: sizeMB,
    sizeBytes: file.size,
    type: file.type,
    lastModified: new Date(file.lastModified).toLocaleDateString(),
  };
};

export const estimateProcessingTime = (file) => {
  const sizeInMB = file.size / (1024 * 1024);
  // Rough estimate: 1MB = ~1 second
  return Math.max(2, Math.ceil(sizeInMB));
};
