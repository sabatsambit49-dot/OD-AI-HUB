import React from 'react';
import { createPortal } from 'react-dom';

const Modal = ({ isOpen, onClose, title, children, maxWidth = "max-w-xl" }) => {
  if (!isOpen) return null;

  // Portal to <body>: an animated/transformed ancestor would otherwise trap `position: fixed`
  // and push the dialog far off screen.
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-on-surface/45 backdrop-blur-sm animate-fade-in">
      <div className={`bg-surface-container-lowest w-full ${maxWidth} rounded-2xl shadow-curator-lg border border-outline-variant/40 overflow-hidden flex flex-col max-h-[90vh] animate-scale-in`}>
        {/* Header */}
        <div className="px-6 py-4 border-b border-outline-variant/25 flex justify-between items-center bg-surface-container-low/60">
          <h3 className="font-headline text-lg font-bold text-on-surface">{title}</h3>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high transition-all"
            aria-label="Close modal"
          >
            <span className="material-symbols-outlined text-xl">close</span>
          </button>
        </div>
        {/* Body */}
        <div className="p-6 overflow-y-auto flex-grow">
          {children}
        </div>
      </div>
    </div>,
    document.body
  );
};

export default Modal;
