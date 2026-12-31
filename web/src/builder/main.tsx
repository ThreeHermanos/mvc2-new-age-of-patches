import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '../site.css';
import '../styles.css';
import './builder.css';
import { App } from './App';

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
