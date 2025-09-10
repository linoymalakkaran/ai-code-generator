import { useState, useEffect, useMemo } from 'react';
import { Editor } from '@monaco-editor/react';
import { FileText, Folder, ChevronRight, ChevronDown, Save } from 'lucide-react';
import { Button } from '@/components/ui/button';
import styles from './CodeViewer.module.scss';

interface FileNode {
  name: string;
  path: string;
  type: 'file' | 'folder';
  children?: FileNode[];
  content?: string;
}

interface CodeViewerProps {
  files: Record<string, string>;
  onFileChange?: (path: string, content: string) => void;
  onSave?: (files: Record<string, string>) => void;
  isReadOnly?: boolean;
}

export const CodeViewer = ({ files, onFileChange, onSave, isReadOnly = false }: CodeViewerProps) => {
  const [selectedFile, setSelectedFile] = useState<string>('');
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set());
  const [modifiedFiles, setModifiedFiles] = useState<Record<string, string>>({});
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);

  // Build file tree from flat file paths
  const fileTree = useMemo(() => {
    const tree: FileNode[] = [];
    const nodeMap: Record<string, FileNode> = {};

    // Debug: log all file paths
    console.log('All available files:', Object.keys(files));

    Object.keys(files).forEach(filePath => {
      // Skip node_modules and other unwanted directories
      if (filePath.includes('node_modules') || 
          filePath.includes('.git') || 
          filePath.includes('dist') || 
          filePath.includes('build')) {
        return;
      }

      // Remove /app/ prefix if present to normalize paths, keep the full structure
      const normalizedPath = filePath.startsWith('/app/') 
        ? filePath.slice(5)  // Remove '/app/' to show full project structure
        : filePath;
      
      console.log('Processing file:', filePath, '-> normalized:', normalizedPath);
      
      const parts = normalizedPath.split('/').filter(Boolean);
      
      let currentPath = '';
      let currentLevel = tree;

      parts.forEach((part, index) => {
        const isLast = index === parts.length - 1;
        currentPath = currentPath ? `${currentPath}/${part}` : part;
        
        let node = nodeMap[currentPath];
        if (!node) {
          node = {
            name: part,
            path: currentPath,
            type: isLast ? 'file' : 'folder',
            children: isLast ? undefined : [],
            content: isLast ? files[filePath] : undefined
          };
          nodeMap[currentPath] = node;
          currentLevel.push(node);
        }

        if (!isLast) {
          currentLevel = node.children!;
        }
      });
    });

    // Sort folders first, then files
    const sortNodes = (nodes: FileNode[]): FileNode[] => {
      return nodes.sort((a, b) => {
        if (a.type === 'folder' && b.type === 'file') return -1;
        if (a.type === 'file' && b.type === 'folder') return 1;
        return a.name.localeCompare(b.name);
      }).map(node => ({
        ...node,
        children: node.children ? sortNodes(node.children) : undefined
      }));
    };

    return sortNodes(tree);
  }, [files]);

  // Auto-select first file
  useEffect(() => {
    if (!selectedFile && Object.keys(files).length > 0) {
      const firstFile = Object.keys(files)[0];
      setSelectedFile(firstFile);
    }
  }, [files, selectedFile]);

  // Auto-expand common folders
  useEffect(() => {
    const commonFolders = new Set(['src', 'components', 'pages', 'app', 'hooks', 'lib', 'assets', 'styles', 'public', 'utils']);
    setExpandedFolders(prev => new Set([...prev, ...commonFolders]));
  }, [fileTree]);

  const toggleFolder = (path: string) => {
    setExpandedFolders(prev => {
      const newSet = new Set(prev);
      if (newSet.has(path)) {
        newSet.delete(path);
      } else {
        newSet.add(path);
      }
      return newSet;
    });
  };

  const getLanguageFromFile = (fileName: string): string => {
    const extension = fileName.split('.').pop()?.toLowerCase();
    switch (extension) {
      case 'ts':
      case 'tsx':
        return 'typescript';
      case 'js':
      case 'jsx':
        return 'javascript';
      case 'css':
        return 'css';
      case 'scss':
      case 'sass':
        return 'scss';
      case 'html':
        return 'html';
      case 'json':
        return 'json';
      case 'md':
        return 'markdown';
      case 'py':
        return 'python';
      default:
        return 'plaintext';
    }
  };

  const handleEditorChange = (value: string | undefined) => {
    if (!selectedFile || isReadOnly) return;
    
    const newContent = value || '';
    setModifiedFiles(prev => ({
      ...prev,
      [selectedFile]: newContent
    }));
    setHasUnsavedChanges(true);
    
    if (onFileChange) {
      onFileChange(selectedFile, newContent);
    }
  };

  const handleSave = () => {
    if (onSave && hasUnsavedChanges) {
      const updatedFiles = { ...files, ...modifiedFiles };
      onSave(updatedFiles);
      setModifiedFiles({});
      setHasUnsavedChanges(false);
    }
  };

  const getCurrentFileContent = () => {
    if (!selectedFile) return '';
    return modifiedFiles[selectedFile] ?? files[selectedFile] ?? '';
  };

  const renderFileNode = (node: FileNode, depth: number = 0): JSX.Element => {
    const isExpanded = expandedFolders.has(node.path);
    
    // Find the actual file path for this node
    const actualFilePath = Object.keys(files).find(path => {
      const normalizedPath = path.startsWith('/app/') 
        ? path.slice(5)  // Remove '/app/' prefix
        : path;
      return normalizedPath === node.path || normalizedPath.endsWith('/' + node.path) || path.endsWith('/' + node.path);
    });
    
    const isSelected = selectedFile === actualFilePath;

    return (
      <div key={node.path}>
        <div
          className={`${styles.fileNodeContainer} ${styles[`depth${depth}`]} ${isSelected ? styles.isSelected : ''}`}
          onClick={() => {
            if (node.type === 'folder') {
              toggleFolder(node.path);
            } else if (actualFilePath) {
              setSelectedFile(actualFilePath);
            }
          }}
        >
          <div className={styles.fileNodeContent}>
            {node.type === 'folder' && (
              <>
                {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                <Folder size={14} />
              </>
            )}
            {node.type === 'file' && <FileText size={14} />}
            <span>{node.name}</span>
            {node.type === 'file' && actualFilePath && modifiedFiles[actualFilePath] && (
              <span className={styles.modifiedIndicator}>●</span>
            )}
          </div>
        </div>
        
        {node.type === 'folder' && isExpanded && node.children && (
          <div>
            {node.children.map(child => renderFileNode(child, depth + 1))}
          </div>
        )}
      </div>
    );
  };

  if (Object.keys(files).length === 0) {
    return (
      <div className={styles.emptyState}>
        <FileText size={48} />
        <div className={styles.emptyTitle}>No files to display</div>
        <div className={styles.emptyText}>Load your project files to start editing</div>
      </div>
    );
  }

  return (
    <div className={styles.codeViewerContainer}>
      <div className={styles.sidebar}>
        <div className={styles.sidebarHeader}>
          <span>Files</span>
          {hasUnsavedChanges && !isReadOnly && (
            <Button
              size="sm"
              onClick={handleSave}
              className="ml-auto h-6 px-2"
            >
              <Save size={12} className="mr-1" />
              Save
            </Button>
          )}
        </div>
        <div className={styles.fileTree}>
          {fileTree.map(node => renderFileNode(node))}
        </div>
      </div>
      
      <div className={styles.editorContainer}>
        {selectedFile ? (
          <>
            <div className={styles.editorHeader}>
              <div className={styles.fileTab}>
                <FileText size={14} />
                <span>{selectedFile.split('/').pop()}</span>
                {modifiedFiles[selectedFile] && (
                  <span className={styles.modifiedIndicator}>●</span>
                )}
              </div>
            </div>
            <Editor
              height="calc(100% - 36px)"
              language={getLanguageFromFile(selectedFile)}
              value={getCurrentFileContent()}
              onChange={handleEditorChange}
              theme="github-dark"
              options={{
                readOnly: isReadOnly,
                minimap: { enabled: true },
                fontSize: 14,
                fontFamily: "'SF Mono', Monaco, 'Cascadia Code', 'Roboto Mono', Consolas, 'Courier New', monospace",
                tabSize: 2,
                wordWrap: 'on',
                automaticLayout: true,
                scrollBeyondLastLine: false,
                renderLineHighlight: 'line',
                selectOnLineNumbers: true,
                roundedSelection: false,
                cursorStyle: 'line',
                cursorBlinking: 'blink',
                folding: true,
                foldingHighlight: true,
                showFoldingControls: 'always',
                matchBrackets: 'always',
                glyphMargin: true,
                lineNumbersMinChars: 3,
                lineDecorationsWidth: 10,
                overviewRulerBorder: false,
                hideCursorInOverviewRuler: true,
                bracketPairColorization: { enabled: true },
                guides: {
                  bracketPairs: true,
                  indentation: true,
                },
                suggest: {
                  showKeywords: true,
                  showSnippets: true,
                },
                quickSuggestions: {
                  other: true,
                  comments: true,
                  strings: true,
                },
                // Disable error highlighting and diagnostics
                renderValidationDecorations: 'off',
                occurrencesHighlight: 'off',
              }}
              beforeMount={(monaco) => {
                // Disable TypeScript and JavaScript diagnostics to remove error highlights
                monaco.languages.typescript.typescriptDefaults.setDiagnosticsOptions({
                  noSemanticValidation: true,
                  noSyntaxValidation: true,
                  noSuggestionDiagnostics: true,
                });
                
                monaco.languages.typescript.javascriptDefaults.setDiagnosticsOptions({
                  noSemanticValidation: true,
                  noSyntaxValidation: true,
                  noSuggestionDiagnostics: true,
                });

                // Define GitHub Dark theme
                monaco.editor.defineTheme('github-dark', {
                  base: 'vs-dark',
                  inherit: true,
                  rules: [
                    { token: '', foreground: 'e6edf3', background: '0d1117' },
                    { token: 'comment', foreground: '7d8590', fontStyle: 'italic' },
                    { token: 'keyword', foreground: 'ff7b72' },
                    { token: 'string', foreground: 'a5d6ff' },
                    { token: 'number', foreground: '79c0ff' },
                    { token: 'type', foreground: 'ffa657' },
                    { token: 'class', foreground: 'ffa657' },
                    { token: 'function', foreground: 'd2a8ff' },
                    { token: 'variable', foreground: 'e6edf3' },
                    { token: 'constant', foreground: '79c0ff' },
                  ],
                  colors: {
                    'editor.background': '#0d1117',
                    'editor.foreground': '#e6edf3',
                    'editorLineNumber.foreground': '#7d8590',
                    'editorLineNumber.activeForeground': '#e6edf3',
                    'editor.selectionBackground': '#264f78',
                    'editor.selectionHighlightBackground': '#264f7880',
                    'editor.lineHighlightBackground': '#21262d',
                    'editorCursor.foreground': '#e6edf3',
                    'editorWhitespace.foreground': '#484f58',
                    'editorIndentGuide.background': '#21262d',
                    'editorIndentGuide.activeBackground': '#30363d',
                    'editor.findMatchBackground': '#ffd33d44',
                    'editor.findMatchHighlightBackground': '#ffd33d22',
                  },
                });
              }}
            />
          </>
        ) : (
          <div className={styles.editorPlaceholder}>
            <FileText size={48} />
            <div className={styles.placeholderTitle}>Select a file to edit</div>
            <div className={styles.placeholderText}>Choose a file from the sidebar to start editing</div>
          </div>
        )}
      </div>
    </div>
  );
};
