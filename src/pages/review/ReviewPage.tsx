import CodePanel from '../../components/CodePanel'

export default function ReviewPage() {
  return (
    <CodePanel
      language="cobol"
      code={`IDENTIFICATION DIVISION.
PROGRAM-ID. SAMPLE.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 TOTAL PIC 9(3).
PROCEDURE DIVISION.
    COMPUTE TOTAL = 100.`}
      highlightLines={[3, 4, 5]}
    />
  )
}
