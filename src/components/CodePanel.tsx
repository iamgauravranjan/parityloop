import { useEffect, useRef, useState } from 'react'
import Editor, { type OnMount, type BeforeMount } from '@monaco-editor/react'

type CodePanelProps = {
  code: string
  language: 'cobol' | 'python' | 'java'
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
    monaco.editor.defineTheme('parityloop', {
      base: 'vs-dark',
      inherit: true,
      rules: [
        { token: 'comment', foreground: '64748b', fontStyle: 'italic' },
        { token: 'keyword', foreground: 'a5b4fc' },
        { token: 'type', foreground: 'f9a8d4' },
        { token: 'string', foreground: '86efac' },
        { token: 'number', foreground: 'fcd34d' },
      ],
      colors: {
        'editor.background': '#121212',
        'editorLineNumber.foreground': '#737373',
        'editorLineNumber.activeForeground': '#d4d4d4',
        'editorGutter.background': '#121212',
      },
    })
    if (!monaco.languages.getLanguages().some(({ id }: { id: string }) => id === 'cobol')) {
      monaco.languages.register({ id: 'cobol' })
      monaco.languages.setMonarchTokensProvider('cobol', {
        ignoreCase: true,
        tokenizer: {
          root: [
            [/^.{6}\*.*$/, 'comment'],
            [/\b(PIC|PICTURE|VALUE|SIGN|LEADING|TRAILING|SEPARATE|COMP-3|COMP|REDEFINES|OCCURS)\b/, 'type'],
            [
              /\b(IDENTIFICATION|ENVIRONMENT|DATA|PROCEDURE|DIVISION|SECTION|PROGRAM-ID|FILE-CONTROL|SELECT|ASSIGN|ORGANIZATION|LINE|SEQUENTIAL|FD|WORKING-STORAGE|FILE|INPUT-OUTPUT|COMPUTE|MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|GIVING|REMAINDER|ROUNDED|ON|SIZE|ERROR|END-COMPUTE|IF|ELSE|END-IF|EVALUATE|WHEN|OTHER|END-EVALUATE|PERFORM|VARYING|FROM|BY|UNTIL|END-PERFORM|READ|AT|END|NOT|END-READ|OPEN|CLOSE|INPUT|OUTPUT|DISPLAY|STOP|RUN|TO|AND|OR)\b/,
              'keyword',
            ],
            [/"[^"]*"/, 'string'],
            [/\b\d+(\.\d+)?\b/, 'number'],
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
      theme="parityloop"
      height={height}
      beforeMount={beforeMount}
      onMount={onMount}
      onChange={(value) => onChange?.(value ?? '')}
      options={{
        lineNumbers: 'on',
        minimap: { enabled: false },
        readOnly,
        fontFamily: '"JetBrains Mono", Consolas, monospace',
        fontSize: 13,
        lineHeight: 20,
        padding: { top: 12, bottom: 12 },
        scrollBeyondLastLine: false,
        renderLineHighlight: 'none',
        smoothScrolling: true,
      }}
    />
  )
}
