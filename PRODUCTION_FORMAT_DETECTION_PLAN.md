# Production-Safe Format Detection Implementation Plan

**Date:** January 26, 2025  
**Objective:** Enable intelligent format detection and processing with production-grade safety, determinism, and cost control.

---

## 🎯 Implementation Phases

### **Phase 0: Operational Hygiene** ✅ (Verify & Fix)
- [x] Fix worker_metrics inserts (already fixed - using details JSONB)
- [ ] Verify clean logs and error visibility
- [ ] Ensure all existing functionality works

### **Phase 1: Deterministic File Profiling** 🔧
**Goal:** Enhanced format detection WITHOUT AI (fast, free, deterministic)

- [ ] Create `file_profiler.py` - Universal file format detection
- [ ] Detect: Excel, CSV, JSON, Binary formats deterministically
- [ ] Extract file metadata (MIME type, structure, headers)
- [ ] Enhanced confidence scoring
- [ ] No AI calls - pure deterministic logic

### **Phase 2: Native Excel Support** 📊
**Goal:** Add Excel parser BEFORE introducing AI

- [ ] Add `pandas` and `openpyxl` dependencies
- [ ] Create `excel_parser.py` - Parse .xlsx/.xls files
- [ ] Detect ERT/IP data in Excel format
- [ ] Convert Excel → Canonical format
- [ ] Test with real Excel files

### **Phase 3: Parser Registry Refactor** 🏗️
**Goal:** Make system extensible and capability-based

- [ ] Create `parser_registry.py` - Capability-based registry
- [ ] Register parsers by format/method capabilities
- [ ] Refactor `importer.py` to use registry
- [ ] Add generic CSV parser (fallback)
- [ ] Add JSON parser (structured data)
- [ ] Maintain backward compatibility

### **Phase 4: AI Fallback (Safe)** 🤖
**Goal:** AI as advisory fallback with strict safety controls

- [ ] Create `ai_detector.py` with safety measures:
  - Strict JSON schema validation
  - Confidence thresholds (min 0.7)
  - File hash caching
  - Token limits (max 2000 tokens)
  - Call limits (max 1 per file)
  - Redaction of sensitive data
- [ ] AI only called when:
  - Traditional detection confidence < 0.5
  - No parser available for detected format
  - Parsing fails with unknown format
- [ ] AI outputs are ADVISORY only
- [ ] Parsing remains deterministic
- [ ] Log all AI interactions

### **Phase 5: Intelligent Error Reporting** 📝
**Goal:** User-friendly errors with guidance (AI-assisted)

- [ ] Create `error_interpreter.py` with same safety measures
- [ ] Generate intelligent error artifacts
- [ ] Provide actionable guidance
- [ ] Cache error interpretations by error hash

---

## 🔒 Safety Measures (All Phases)

### AI Safety Controls
1. **Strict JSON Schemas** - Validate all AI responses
2. **Confidence Thresholds** - Min 0.7 for AI detection
3. **Data Redaction** - Remove sensitive data before AI calls
4. **Caching** - Cache by file hash (SHA256)
5. **Rate Limiting** - Max 1 AI call per file
6. **Token Limits** - Max 2000 tokens per request
7. **Advisory Only** - AI outputs never execute directly
8. **Deterministic Parsing** - Parsing logic never uses AI

### Operational Safety
1. **Backward Compatibility** - Existing CSV flows unchanged
2. **Graceful Degradation** - Fallback to basic errors if AI fails
3. **Comprehensive Logging** - All AI interactions logged
4. **Error Visibility** - Real errors always visible in logs
5. **Testing** - Validate each phase before proceeding

---

## 📋 Implementation Checklist

### Phase 0: Operational Hygiene
- [x] Verify worker_metrics fix
- [ ] Check for any remaining log noise
- [ ] Verify error visibility

### Phase 1: Deterministic File Profiling
- [ ] Create `workers/python/worker/parsers/file_profiler.py`
- [ ] Add MIME type detection
- [ ] Add Excel format detection (magic bytes)
- [ ] Add JSON format detection
- [ ] Add binary format detection
- [ ] Integrate with `importer.py`
- [ ] Test with various file types

### Phase 2: Native Excel Support
- [ ] Update `requirements.txt` (pandas, openpyxl)
- [ ] Create `workers/python/worker/parsers/excel_parser.py`
- [ ] Implement Excel → ERT canonical conversion
- [ ] Add Excel format detection to profiler
- [ ] Test with real Excel files
- [ ] Update `importer.py` to use Excel parser

### Phase 3: Parser Registry
- [ ] Create `workers/python/worker/parsers/registry.py`
- [ ] Define parser interface
- [ ] Register CSV parser
- [ ] Register Excel parser
- [ ] Register JSON parser
- [ ] Register generic parser (fallback)
- [ ] Refactor `importer.py` to use registry
- [ ] Test backward compatibility

### Phase 4: AI Fallback (Safe)
- [ ] Update `requirements.txt` (openai)
- [ ] Create `workers/python/worker/parsers/ai_detector.py`
- [ ] Implement safety measures:
  - [ ] JSON schema validation
  - [ ] Confidence thresholds
  - [ ] File hash caching
  - [ ] Token limits
  - [ ] Call limits
  - [ ] Data redaction
- [ ] Integrate as fallback in `importer.py`
- [ ] Add comprehensive logging
- [ ] Test with unknown formats

### Phase 5: Intelligent Errors
- [ ] Create `workers/python/worker/ai/error_interpreter.py`
- [ ] Implement same safety measures
- [ ] Generate error artifacts
- [ ] Integrate with ingestion pipeline
- [ ] Test error scenarios

---

## 🧪 Validation Strategy

### Per-Phase Validation
1. **Unit Tests** - Test each component in isolation
2. **Integration Tests** - Test with real files
3. **Regression Tests** - Ensure existing flows work
4. **Performance Tests** - Verify no degradation
5. **Safety Tests** - Verify AI safety measures

### End-to-End Validation
1. Test with known formats (CSV, Excel)
2. Test with unknown formats (should get intelligent errors)
3. Test with corrupted files (should fail gracefully)
4. Test AI fallback (should only trigger when needed)
5. Test error reporting (should be user-friendly)

---

## 📊 Success Criteria

### Phase 1 (File Profiling)
- ✅ Detects Excel files correctly
- ✅ Detects JSON files correctly
- ✅ Detects binary files correctly
- ✅ No false positives
- ✅ Fast (< 100ms per file)

### Phase 2 (Excel Support)
- ✅ Parses Excel files successfully
- ✅ Converts to canonical format
- ✅ Handles various Excel structures
- ✅ Backward compatible with CSV

### Phase 3 (Parser Registry)
- ✅ All existing parsers work
- ✅ New parsers can be added easily
- ✅ Fallback to generic parser works
- ✅ No breaking changes

### Phase 4 (AI Fallback)
- ✅ AI only called when needed
- ✅ All safety measures enforced
- ✅ Caching works correctly
- ✅ Costs controlled
- ✅ Deterministic parsing maintained

### Phase 5 (Intelligent Errors)
- ✅ User-friendly error messages
- ✅ Actionable guidance provided
- ✅ Error artifacts created
- ✅ Costs controlled

---

**Status:** 🚀 **READY FOR IMPLEMENTATION**  
**Next:** Proceed with Phase 0 validation, then Phase 1
