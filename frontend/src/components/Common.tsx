import React from 'react';
import type {IconType} from '../types';

export function StatusPill({value}:{value?:string|null}){const safe=String(value||'UNKNOWN');const tone=['SUCCESS','RENDERED','ANALYZED','PASS','APPROVED','PUBLICATION_READY','PUBLICATION_APPROVED','DEVELOPMENT_CANDIDATE'].includes(safe)?'ok':['FAILED','BLOCKED','FAIL','NEEDS_FIX','REJECTED','QA_REJECTED'].includes(safe)?'bad':['RUNNING','PENDING','STALE','AUDIO_LISTENING_PENDING','NOT_READY'].includes(safe)?'run':'idle';return <span className={`pill ${tone}`}><i/>{safe.replaceAll('_',' ')}</span>}
export function Empty({icon:Icon,title,text,action}:{icon:IconType,title:string,text:string,action?:React.ReactNode}){return <div className="empty"><div className="empty-icon"><Icon size={24}/></div><h3>{title}</h3><p>{text}</p>{action}</div>}
