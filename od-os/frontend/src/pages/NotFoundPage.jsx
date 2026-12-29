import React from 'react';
import { Link } from 'react-router-dom';

const NotFoundPage = () => (
  <div className="max-w-xl mx-auto px-6 py-24 text-center">
    <h1 className="font-headline text-3xl font-bold text-on-surface mb-3">Page not found</h1>
    <p className="text-on-surface-variant mb-8">There is nothing at this address.</p>
    <Link to="/" className="text-primary font-semibold hover:underline">Back to Home</Link>
  </div>
);

export default NotFoundPage;
