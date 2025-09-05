import { useState, useEffect, useMemo } from 'react';
import { Editor } from '@monaco-editor/react';
import { FileText, Folder, ChevronRight, ChevronDown, Save } from 'lucide-react';
import styled from 'styled-components';
import { Button } from '@/components/ui/button';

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
        <FileNodeContainer
          depth={depth}
          isSelected={isSelected}
          onClick={() => {
            if (node.type === 'folder') {
              toggleFolder(node.path);
            } else if (actualFilePath) {
              setSelectedFile(actualFilePath);
            }
          }}
        >
          <FileNodeContent>
            {node.type === 'folder' && (
              <>
                {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                <Folder size={14} />
              </>
            )}
            {node.type === 'file' && <FileText size={14} />}
            <span>{node.name}</span>
            {node.type === 'file' && actualFilePath && modifiedFiles[actualFilePath] && (
              <ModifiedIndicator>●</ModifiedIndicator>
            )}
          </FileNodeContent>
        </FileNodeContainer>
        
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
      <EmptyState>
        <FileText size={48} />
        <EmptyTitle>No files to display</EmptyTitle>
        <EmptyText>Load your project files to start editing</EmptyText>
      </EmptyState>
    );
  }

  return (
    <CodeViewerContainer>
      <Sidebar>
        <SidebarHeader>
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
        </SidebarHeader>
        <FileTree>
          {fileTree.map(node => renderFileNode(node))}
        </FileTree>
      </Sidebar>
      
      <EditorContainer>
        {selectedFile ? (
          <>
            <EditorHeader>
              <FileTab>
                <FileText size={14} />
                <span>{selectedFile.split('/').pop()}</span>
                {modifiedFiles[selectedFile] && (
                  <ModifiedIndicator>●</ModifiedIndicator>
                )}
              </FileTab>
            </EditorHeader>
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
          <EditorPlaceholder>
            <FileText size={48} />
            <PlaceholderTitle>Select a file to edit</PlaceholderTitle>
            <PlaceholderText>Choose a file from the sidebar to start editing</PlaceholderText>
          </EditorPlaceholder>
        )}
      </EditorContainer>
    </CodeViewerContainer>
  );
};

const CodeViewerContainer = styled.div`
  display: flex;
  height: 100%;
  background: #0d1117;
  color: #e6edf3;
  font-family: 'SF Mono', Monaco, 'Cascadia Code', 'Roboto Mono', Consolas, 'Courier New', monospace;
`;

const Sidebar = styled.div`
  width: 320px;
  background: #161b22;
  border-right: 1px solid #30363d;
  display: flex;
  flex-direction: column;
  min-width: 200px;
  max-width: 500px;
`;

const SidebarHeader = styled.div`
  padding: 12px 16px;
  border-bottom: 1px solid #30363d;
  font-size: 14px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #161b22;
  color: #f0f6fc;
`;

const FileTree = styled.div`
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
  
  &::-webkit-scrollbar {
    width: 8px;
  }
  
  &::-webkit-scrollbar-track {
    background: #161b22;
  }
  
  &::-webkit-scrollbar-thumb {
    background: #30363d;
    border-radius: 4px;
  }
  
  &::-webkit-scrollbar-thumb:hover {
    background: #484f58;
  }
`;

const FileNodeContainer = styled.div<{ depth: number; isSelected?: boolean }>`
  padding: 4px 8px 4px ${({ depth }) => 12 + depth * 16}px;
  cursor: pointer;
  font-size: 14px;
  background: ${({ isSelected }) => isSelected ? '#1f6feb' : 'transparent'};
  color: ${({ isSelected }) => isSelected ? '#ffffff' : '#e6edf3'};
  border-radius: 6px;
  margin: 1px 8px;
  transition: background-color 0.1s ease;
  
  &:hover {
    background: ${({ isSelected }) => isSelected ? '#1f6feb' : '#21262d'};
  }
`;

const FileNodeContent = styled.div`
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 2px 0;
  
  svg {
    flex-shrink: 0;
  }
`;

const ModifiedIndicator = styled.span`
  color: #f85149;
  margin-left: auto;
  font-size: 12px;
  line-height: 1;
  font-weight: bold;
`;

const EditorContainer = styled.div`
  flex: 1;
  background: #0d1117;
  display: flex;
  flex-direction: column;
`;

const EditorHeader = styled.div`
  background: #161b22;
  border-bottom: 1px solid #30363d;
  display: flex;
  align-items: center;
  padding: 0;
  height: 36px;
  min-height: 36px;
`;

const FileTab = styled.div`
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: #0d1117;
  border-right: 1px solid #30363d;
  color: #e6edf3;
  font-size: 13px;
  min-width: 0;
  
  span {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
`;

const EditorPlaceholder = styled.div`
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #7d8590;
  background: #0d1117;
`;

const PlaceholderTitle = styled.div`
  font-size: 20px;
  font-weight: 600;
  margin-top: 16px;
  color: #f0f6fc;
`;

const PlaceholderText = styled.div`
  font-size: 14px;
  margin-top: 8px;
  color: #8b949e;
`;

const EmptyState = styled.div`
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  background: #0d1117;
  color: #7d8590;
`;

const EmptyTitle = styled.div`
  font-size: 20px;
  font-weight: 600;
  margin-top: 16px;
  color: #f0f6fc;
`;

const EmptyText = styled.div`
  font-size: 14px;
  margin-top: 8px;
  color: #8b949e;
`;
