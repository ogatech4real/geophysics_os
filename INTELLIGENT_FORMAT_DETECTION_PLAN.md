# Intelligent Format Detection & Processing - Implementation Plan

**Date:** January 26, 2025  
**Objective:** Enable the app to intelligently process ANY geophysical data in ANY format from ANY equipment using AI-assisted detection and interpretation.

---

## 📊 Current State Analysis

### ✅ What We Have

1. **OpenAI Integration (Partial)**
   - ✅ `/api/ai/interpret-run` - AI interpretation of QC results (POST-run)
   - ✅ Uses GPT-4o-mini for structured interpretation
   - ✅ Rate limiting and usage tracking
   - ❌ **NOT used for format detection** (only for post-QC interpretation)

2. **Format Detection (Limited)**
   - ✅ `detect_ert_csv_format()` - Detects ERT/IP CSV formats
   - ✅ Confidence scoring system
   - ✅ Signal-based detection (markers, headers)
   - ❌ **Only handles CSV files**
   - ❌ **Only detects ERT/IP methods**
   - ❌ **No Excel/JSON/Binary support**

3. **Parser System (Hardcoded)**
   - ✅ `parse_ert_csv()` - Parses ERT CSV files
   - ✅ Supports Syscal, AGI, generic CSV
   - ❌ **No parser registry** (not extensible)
   - ❌ **No Excel parser** (`.xlsx` files fail)
   - ❌ **No generic format handler**

4. **Error Reporting (Basic)**
   - ✅ Structured error reports (`create_error_report()`)
   - ✅ Error classification (transient vs permanent)
   - ❌ **No AI-assisted error interpretation**
   - ❌ **No user guidance generation**
   - ❌ **No intelligent suggestions**

5. **Ingestion Pipeline (Not Extensible)**
   - ✅ `run_ingestion()` - Downloads, detects, parses, normalizes
   - ❌ **Hardcoded to ERT CSV only**
   - ❌ **No fallback for unknown formats**
   - ❌ **No AI-assisted format detection**

---

## 🎯 Target Architecture

### Vision: Intelligent Universal Data Processor

```
User Uploads File (ANY format)
    ↓
1. AI-Assisted Format Detection
   - Analyze file content with OpenAI
   - Detect: method, format, equipment, structure
   - Generate confidence scores
   - Identify parsing strategy
    ↓
2. Intelligent Parser Selection
   - Route to appropriate parser (CSV, Excel, JSON, Binary)
   - Fallback to AI-assisted parsing if no parser exists
   - Generate intelligent error reports if parsing fails
    ↓
3. Canonical Normalization
   - Convert to canonical schema
   - Validate structure
   - Generate intelligent QC if validation fails
    ↓
4. Processing
   - Run appropriate workflow
   - Generate artifacts
    ↓
5. AI Interpretation (Existing)
   - Generate intelligent reports
   - Provide user guidance
```

---

## 🔍 Gap Analysis

### Critical Gaps

1. **Format Detection**
   - ❌ No AI-assisted detection
   - ❌ Only CSV detection
   - ❌ No Excel/JSON/Binary detection
   - ❌ No equipment identification

2. **Parser System**
   - ❌ No parser registry
   - ❌ No Excel parser
   - ❌ No generic parser
   - ❌ No AI-assisted parsing fallback

3. **Error Handling**
   - ❌ No AI-assisted error interpretation
   - ❌ No user guidance generation
   - ❌ No intelligent suggestions

4. **Ingestion Pipeline**
   - ❌ Hardcoded to ERT CSV
   - ❌ No extensibility
   - ❌ No fallback mechanisms

---

## 🏗️ Proposed Implementation

### Phase 1: AI-Assisted Format Detection

**New Component:** `workers/python/worker/parsers/ai_detector.py`

**Capabilities:**
- Use OpenAI to analyze file content
- Detect: method, format, equipment, structure
- Generate parsing strategy
- Provide confidence scores
- Generate intelligent error reports if detection fails

**Integration Points:**
- Called from `importer.py` when traditional detection fails
- Falls back to traditional detection if AI unavailable
- Generates intelligent reports for unknown formats

### Phase 2: Extensible Parser Registry

**New Component:** `workers/python/worker/parsers/registry.py`

**Capabilities:**
- Register parsers by format/method
- Route to appropriate parser
- Fallback to AI-assisted parsing
- Support for: CSV, Excel, JSON, Binary formats

**Parsers to Add:**
- Excel parser (`.xlsx`, `.xls`)
- JSON parser (structured data)
- Generic CSV parser (fallback)
- AI-assisted parser (for unknown formats)

### Phase 3: Intelligent Error Reporting

**New Component:** `workers/python/worker/ai/error_interpreter.py`

**Capabilities:**
- Use OpenAI to interpret errors
- Generate user-friendly error messages
- Provide actionable guidance
- Suggest fixes or workarounds
- Create intelligent error artifacts

**Integration Points:**
- Called when ingestion fails
- Called when parsing fails
- Called when format detection fails
- Generates `intelligent_error_report` artifacts

### Phase 4: Enhanced Ingestion Pipeline

**Refactor:** `workers/python/worker/importer.py`

**New Flow:**
1. Try traditional detection (fast, deterministic)
2. If low confidence → Try AI-assisted detection
3. Route to appropriate parser
4. If parsing fails → Generate intelligent error report
5. Always provide user guidance

---

## 📋 Implementation Checklist

### Phase 1: AI Format Detection

- [ ] Create `workers/python/worker/parsers/ai_detector.py`
- [ ] Add OpenAI API client to worker
- [ ] Create format detection prompt template
- [ ] Integrate with `importer.py`
- [ ] Add fallback to traditional detection
- [ ] Test with various file formats

### Phase 2: Parser Registry

- [ ] Create `workers/python/worker/parsers/registry.py`
- [ ] Refactor existing parsers to use registry
- [ ] Add Excel parser (`openpyxl` or `pandas`)
- [ ] Add JSON parser
- [ ] Add generic CSV parser
- [ ] Add AI-assisted parser (fallback)
- [ ] Update `importer.py` to use registry

### Phase 3: Intelligent Error Reporting

- [ ] Create `workers/python/worker/ai/error_interpreter.py`
- [ ] Create error interpretation prompt template
- [ ] Generate intelligent error artifacts
- [ ] Integrate with ingestion pipeline
- [ ] Integrate with workflow execution
- [ ] Test error scenarios

### Phase 4: Enhanced Ingestion

- [ ] Refactor `importer.py` for extensibility
- [ ] Add multi-stage detection (traditional → AI)
- [ ] Add parser routing
- [ ] Add intelligent error handling
- [ ] Update error messages
- [ ] Test end-to-end flow

---

## 🔧 Technical Requirements

### Dependencies to Add

```python
# workers/python/requirements.txt additions
openai>=1.0.0  # OpenAI API client
pandas>=2.0.0   # Excel/CSV parsing
openpyxl>=3.1.0  # Excel file reading
```

### Environment Variables

```bash
# Required for AI features
OPENAI_API_KEY=sk-...  # Already exists for interpretation
```

### File Structure

```
workers/python/worker/
├── parsers/
│   ├── __init__.py
│   ├── registry.py          # NEW: Parser registry
│   ├── detector.py          # Enhanced: Add AI detection
│   ├── ai_detector.py       # NEW: AI-assisted detection
│   ├── ert_csv.py           # Existing
│   ├── excel.py             # NEW: Excel parser
│   ├── json_parser.py       # NEW: JSON parser
│   └── generic.py           # NEW: Generic/fallback parser
├── ai/
│   ├── __init__.py
│   ├── error_interpreter.py # NEW: AI error interpretation
│   └── format_detector.py   # NEW: AI format detection (alternative location)
└── importer.py              # Refactored: Use registry + AI
```

---

## 🎨 User Experience Flow

### Scenario 1: Excel File Upload (Current - Fails)

```
User uploads: moloko_asipadata.xlsx
    ↓
Ingestion tries: detect_ert_csv_format()
    ↓
Fails: "Failed to decode file as UTF-8"
    ↓
Error: "Parsing failed: ..."
    ↓
User sees: Generic error message
```

### Scenario 2: Excel File Upload (Proposed - Succeeds)

```
User uploads: moloko_asipadata.xlsx
    ↓
1. Traditional detection: Low confidence (not CSV)
    ↓
2. AI-assisted detection:
   - Analyzes file structure
   - Detects: "ERT/IP data in Excel format"
   - Identifies: Equipment type, column structure
   - Confidence: 0.85
    ↓
3. Parser selection: Excel parser
    ↓
4. Parse Excel → Canonical format
    ↓
5. Process → Generate artifacts
    ↓
Success: User sees results
```

### Scenario 3: Unknown Format (Proposed - Intelligent Error)

```
User uploads: proprietary_binary.dat
    ↓
1. Traditional detection: Unknown
    ↓
2. AI-assisted detection:
   - Analyzes file structure
   - Detects: "Binary format, possibly seismic"
   - Confidence: 0.45 (low)
    ↓
3. AI-assisted parsing attempt:
   - Tries to extract structure
   - Partial success or failure
    ↓
4. Generate intelligent error report:
   - "Detected: Binary format, possibly seismic data"
   - "Issue: No parser available for this format"
   - "Suggestions: Convert to CSV/JSON, or contact support"
   - "What we found: [structure analysis]"
    ↓
User sees: Intelligent error with guidance
```

---

## 📝 Implementation Details

### 1. AI Format Detection Prompt Template

```python
def build_format_detection_prompt(file_content_sample: str, filename: str) -> str:
    return f"""
You are a geophysical data format detection expert.

File name: {filename}
File content sample (first 2000 characters):
{file_content_sample}

Analyze this file and determine:
1. Geophysical method (ERT, IP, Seismic, GPR, Magnetics, Gravity, EM, or unknown)
2. File format (CSV, Excel, JSON, Binary, or unknown)
3. Equipment/vendor (if identifiable from headers/metadata)
4. Data structure (columns, rows, organization)
5. Confidence level (0.0-1.0)

Return JSON with:
{{
  "method": "ert" | "ip" | "seismic" | "gpr" | "magnetics" | "gravity" | "em" | "unknown",
  "format": "csv" | "excel" | "json" | "binary" | "unknown",
  "equipment": "syscal" | "agi" | "unknown" | ...,
  "structure": {{
    "has_headers": true/false,
    "column_count": number,
    "row_count": number (if determinable),
    "key_columns": ["column1", "column2", ...],
    "data_types": {{"column1": "float", ...}}
  }},
  "confidence": 0.0-1.0,
  "reasoning": "Explanation of detection",
  "parsing_strategy": "suggested approach",
  "warnings": ["any issues or limitations"]
}}
"""
```

### 2. Parser Registry Interface

```python
class ParserRegistry:
    def register(self, format_type: str, method: str, parser: Callable):
        """Register a parser for format/method combination."""
    
    def get_parser(self, format_type: str, method: str) -> Optional[Callable]:
        """Get parser for format/method."""
    
    def parse(self, content: bytes, format_type: str, method: str) -> Dict[str, Any]:
        """Parse content using registered parser or fallback."""
```

### 3. AI Error Interpreter

```python
def interpret_error_with_ai(
    error: Exception,
    file_content_sample: str,
    detection_result: Dict[str, Any],
    openai_api_key: str,
) -> Dict[str, Any]:
    """Use AI to generate intelligent error interpretation."""
    # Build prompt with error context
    # Call OpenAI
    # Return structured interpretation with guidance
```

---

## 🚀 Migration Strategy

### Step 1: Add AI Detection (Non-Breaking)
- Add AI detection as fallback
- Keep existing detection as primary
- Test with known formats first

### Step 2: Add Excel Parser (Non-Breaking)
- Add Excel parser to registry
- Test with Excel files
- Keep CSV as primary

### Step 3: Refactor Ingestion (Breaking - Requires Testing)
- Refactor `importer.py` to use registry
- Update all workflows
- Test thoroughly

### Step 4: Add Intelligent Errors (Enhancement)
- Add AI error interpretation
- Generate intelligent artifacts
- Update UI to display guidance

---

## ⚠️ Considerations

### Cost Management
- AI calls are expensive
- Use traditional detection first (free)
- Only use AI when confidence is low
- Cache detection results
- Rate limit AI calls

### Reliability
- AI can be unreliable
- Always have fallback
- Validate AI responses
- Log all AI interactions

### Performance
- AI calls add latency
- Use async where possible
- Cache results
- Optimize prompts

---

## 📊 Success Metrics

1. **Format Support**
   - ✅ Excel files processed successfully
   - ✅ Unknown formats generate intelligent errors
   - ✅ User guidance provided for failures

2. **Detection Accuracy**
   - ✅ >90% correct method detection
   - ✅ >80% correct format detection
   - ✅ Intelligent errors for failures

3. **User Experience**
   - ✅ Clear error messages
   - ✅ Actionable guidance
   - ✅ Reduced support requests

---

## 🎯 Next Steps

1. **Review this plan** - Confirm approach
2. **Prioritize phases** - Which phase first?
3. **Set up OpenAI** - Ensure API key available
4. **Implement Phase 1** - AI format detection
5. **Test with real files** - Excel, unknown formats
6. **Iterate** - Refine based on results

---

**Status:** 📋 **PLAN READY FOR REVIEW**  
**Action Required:** Review and approve before implementation
