# CNIPA Patent Format Guide

Use this reference when drafting patent applications for filing with CNIPA (China National Intellectual Property Administration).

## When to Read

- Read when `JURISDICTION = "CN"` or `JURISDICTION = "ALL"`
- Read before writing claims in CNIPA two-part format
- Read during `/jurisdiction-format` for CNIPA output
- Read when choosing between an invention patent and a utility model

## Applicable Law and Regulations

- Patent Law of the People's Republic of China (2020 amendment)
- Implementing Regulations of the Patent Law
- Guidelines for Patent Examination (2023 revision)

## Document Structure

A CNIPA patent application consists of:

### 1. Claims

**Format rules:**
- Independent claims use two-part form:
  - Preamble: Known technical features shared with the closest prior art
  - Characterizing portion: Following `"characterized in that"` -- the novel inventive features
- Dependent claims: `"The [subject] according to claim X, characterized in that ..."`
- Each claim must recite a single technical solution
- Claims must be clear, concise, and fully supported by the description
- Method claims: `"A method for ..., characterized in that it comprises the following steps:"`
- Apparatus claims: `"An apparatus/device/system for ..., characterized in that it comprises:"`

**Numbering:**
- Continuous Arabic numerals: Claim 1, Claim 2, ...
- Dependent claims must reference prior claims by number
- Multiple dependent claims are allowed but should be used sparingly

**Example structure:**
```text
1. A method for [technical subject], comprising:
   [known technical features in the preamble];
   characterized in that it further comprises:
   [inventive technical features in the characterizing portion].

2. The method according to claim 1, characterized in that said [technical feature] specifically comprises ...
```

### 2. Description

Required sections in order:

#### Title of Invention
- Concise, typically under 25 words/characters
- Must reflect technical content, not marketing language
- No trademarks, no vague adjectives like "novel" or "improved"

#### Technical Field
- 1-2 sentences identifying the technical domain
- Include IPC classification references where appropriate

#### Background Technology
- Describe the closest prior art
- Identify specific technical deficiencies
- Not a literature review -- directly sets up the problem solved by the invention
- Cite specific prior art documents where possible

#### Summary of Invention
Three parts:
1. **Technical Problem to Solve**: Derived from background deficiencies
2. **Technical Solution**: How the invention solves the problem, matching claim scope
3. **Beneficial Effects**: Structural or quantifiable advantages over prior art

#### Brief Description of Drawings
- List each figure with a one-sentence description
- Format: `"FIG. 1 is a schematic diagram of ...; FIG. 2 is a flowchart of ...;"`

#### Detailed Description of Embodiments
- At least one complete embodiment
- Reference numerals must match figures exactly
- Sufficient detail for a skilled person (POSITA) to practice
- Include specific parameters, ranges, and materials where applicable
- Multiple embodiments strengthen claim support

### 3. Abstract

- Maximum 300 words/characters
- Summarizes the technical solution and key advantages
- Used for search purposes only, not claim-scope interpretation

### 4. Abstract Drawing

- Select the most representative figure from the application

### 5. Drawings

- Numbered sequentially: FIG. 1, FIG. 2, ...
- Reference numerals in Arabic: 101, 102, 103...
- No text in figures except reference numerals and standard symbols
- Black and white preferred; color only when necessary

## Length Limits and Practical Constraints

| Item | Limit |
|------|-------|
| Title | Concise (~25 characters/words max) |
| Abstract | 300 words/characters maximum |
| Claims | No hard limit; 10-20 focused claims typical |
| Description | No hard limit; excessive length delays examination |
| Figures | No hard limit; fee increases per page |

## Utility Model Specific Rules

- Covers only product shape, structure, or their combination
- NO method claims allowed
- NO process claims allowed
- Lower inventive-step requirement than an invention patent
- Formal examination only (no substantive examination)
- Faster grant (typically 6-8 months vs. 2-4 years) and 10-year term (vs. 20 years)

## Critical CNIPA Patent Writing Rules

### Claims

1. **Continuous numbering required**: Number claims 1, 2, 3, ... sequentially without gaps. Independent and dependent claims are intermixed rather than grouped separately.
2. **No experimental results in claims**: Recite ONLY structural features or method steps — never signal measurement results or empirical metrics.
3. **Two-part form**: Separate minimal known context (preamble) from inventive features (characterizing portion) with `"characterized in that"`.

### Specification

4. **No experimental benchmarks in Detailed Description**: Teach HOW to make and use the invention; omit accuracy tables, detection rates, or empirical paper benchmarks.
5. **Formulas and circuit/mathematical models go in Detailed Description, NOT Summary**: Keep Summary high-level (problem + solution + advantages).
6. **Beneficial Effects must be tied to structure**: Frame advantages structurally rather than making ungrounded numerical claims.
7. **Consistent antecedent basis**: After introducing a component with `"a"`/`"an"`, refer back to it consistently with `"said"`/`"the"`.
