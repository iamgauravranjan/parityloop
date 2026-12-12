import { useEffect, useRef, useState } from 'react'
import Editor, { type OnMount, type BeforeMount } from '@monaco-editor/react'

type CodePanelProps = {
  code: string
  language: 'cobol' | 'python'
  highlightLines?: number[]
  readOnly?: boolean
  height?: string
  onChange?: (code: string) => void
}

type MonacoEditorInstance = Parameters<OnMount>[0]
type MonacoApi = Parameters<BeforeMount>[0]
type DecorationsCollection = ReturnType<MonacoEditorInstance['createDecorationsCollection']>

function updateHighlights(
  monaco: MonacoApi,
  editor: MonacoEditorInstance,
  decorations: DecorationsCollection,
  highlightLines: number[],
) {
  decorations.clear()
  decorations.set(
    highlightLines.map((line) => ({
      range: new monaco.Range(line, 1, line, 1),
      options: { isWholeLine: true, className: 'code-highlight-line' },
    })),
  )
  if (highlightLines[0] !== undefined) editor.revealLineInCenter(highlightLines[0])
}

export default function CodePanel({
  code,
  language,
  highlightLines = [],
  readOnly = true,
  height = '400px',
  onChange,
}: CodePanelProps) {
  const editorRef = useRef<MonacoEditorInstance | null>(null)
  const monacoRef = useRef<MonacoApi | null>(null)
  const decorationsRef = useRef<DecorationsCollection | null>(null)
  const [editorMounted, setEditorMounted] = useState(false)

  const beforeMount: BeforeMount = (monaco) => {
    if (!monaco.languages.getLanguages().some(({ id }: { id: string }) => id === 'cobol')) {
      monaco.languages.register({ id: 'cobol' })
      monaco.languages.setMonarchTokensProvider('cobol', {
        tokenizer: {
          root: [
            [/\b(IDENTIFICATION|DIVISION|PROCEDURE|COMPUTE|MOVE|ADD|IF|ELSE|END-IF|PERFORM|PIC)\b/i, 'keyword'],
            [/"[^"]*"/, 'string'],
            [/\d+/, 'number'],
          ],
        },
      })
    }
  }

  const onMount: OnMount = (editor, monaco) => {
    editorRef.current = editor
    monacoRef.current = monaco
    decorationsRef.current = editor.createDecorationsCollection()
    updateHighlights(monaco, editor, decorationsRef.current, highlightLines)
    setEditorMounted(true)
  }

  useEffect(() => {
    const editor = editorRef.current
    const monaco = monacoRef.current
    const decorations = decorationsRef.current
    if (!editorMounted || !editor || !monaco || !decorations) return
    updateHighlights(monaco, editor, decorations, highlightLines)
  }, [highlightLines, editorMounted])

  return (
    <Editor
      value={code}
      language={language}
      theme="vs-dark"
      height={height}
      beforeMount={beforeMount}
      onMount={onMount}
      onChange={(value) => onChange?.(value ?? '')}
      options={{ lineNumbers: 'on', minimap: { enabled: false }, readOnly }}
    />
  )
}
