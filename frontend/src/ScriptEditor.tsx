import {useEffect, useRef} from 'react';
import * as monaco from 'monaco-editor';
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker';

(self as {MonacoEnvironment?: {getWorker: () => Worker}}).MonacoEnvironment = {
  getWorker: () => new EditorWorker(),
};

type ScriptEditorProps = {
  height?: string;
  language?: string;
  theme?: string;
  value?: string;
  onChange?: (value: string | undefined) => void;
  options?: monaco.editor.IStandaloneEditorConstructionOptions;
};

export default function ScriptEditor({
  height = '540px',
  language = 'markdown',
  theme = 'vs-dark',
  value = '',
  onChange,
  options,
}: ScriptEditorProps) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const editorRef = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const onChangeRef = useRef(onChange);
  const suppressRef = useRef(false);
  onChangeRef.current = onChange;

  useEffect(() => {
    const el = hostRef.current;
    if (!el) return;
    const model = monaco.editor.createModel(value, language);
    const editor = monaco.editor.create(el, {
      model,
      theme,
      automaticLayout: true,
      // Disable background async Delayer features that reject with CancellationError on fast tab switches.
      occurrencesHighlight: 'off',
      folding: false,
      links: false,
      wordBasedSuggestions: 'off',
      quickSuggestions: false,
      stickyScroll: {enabled: false},
      ...options,
    });
    editorRef.current = editor;
    const sub = editor.onDidChangeModelContent(() => {
      if (suppressRef.current) return;
      onChangeRef.current?.(editor.getValue());
    });
    return () => {
      sub.dispose();
      editor.setModel(null);
      editor.dispose();
      model.dispose();
      editorRef.current = null;
    };
    // Mount once with initial language/theme/options; value sync happens in the effect below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const editor = editorRef.current;
    if (!editor) return;
    const nextValue = value ?? '';
    if (editor.getValue() === nextValue) return;
    const model = editor.getModel();
    if (!model) return;
    suppressRef.current = true;
    try {
      editor.pushUndoStop();
      editor.executeEdits('external-sync', [
        {range: model.getFullModelRange(), text: nextValue, forceMoveMarkers: true},
      ]);
      editor.pushUndoStop();
    } finally {
      suppressRef.current = false;
    }
  }, [value]);

  useEffect(() => {
    monaco.editor.setTheme(theme);
  }, [theme]);

  useEffect(() => {
    if (options && editorRef.current) {
      editorRef.current.updateOptions(options);
    }
  }, [options]);

  return <div ref={hostRef} style={{width: '100%', height}} data-testid="monaco-script-editor" />;
}
