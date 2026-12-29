import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import { useAuth } from '../../context/AuthContext';

const AddCourseModal = ({ isOpen, onClose, onSuccess, coachingId, initialData }) => {
  const { isEditor } = useAuth();
  const [formData, setFormData] = useState({
    course_name: '',
    exam_category: '',
    subjects: '',
    mode: '',
    price: '',
    description: '',
    syllabus_url: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      if (initialData) {
        setFormData({
          course_name: initialData.course_name || '',
          exam_category: initialData.exam_category || '',
          subjects: initialData.subjects || '',
          mode: initialData.mode || '',
          price: initialData.price !== undefined && initialData.price !== null ? initialData.price : '',
          description: initialData.description || '',
          syllabus_url: initialData.syllabus_url || '',
        });
      } else {
        setFormData({
          course_name: '',
          exam_category: '',
          subjects: '',
          mode: '',
          price: '',
          description: '',
          syllabus_url: '',
        });
      }
      setError('');
    }
  }, [isOpen, initialData]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.course_name.trim()) {
      setError('Course name is required');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const { addCourse, updateCourse } = await import('../../api/coachingApi');
      const payload = {
        course_name: formData.course_name,
        exam_category: formData.exam_category || undefined,
        subjects: formData.subjects || undefined,
        mode: formData.mode || undefined,
        price: formData.price !== '' ? parseFloat(formData.price) : undefined,
        description: formData.description || undefined,
        syllabus_url: formData.syllabus_url || undefined,
      };
      if (initialData) {
        await updateCourse(coachingId, initialData.id, payload);
      } else {
        await addCourse(coachingId, payload);
      }
      onSuccess();
      onClose();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save course');
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={initialData ? 'Edit Course' : 'Add New Course'} maxWidth="max-w-lg">
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="bg-error-container text-on-error-container p-4 rounded-xl text-sm font-label">
            {error}
          </div>
        )}

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Course Name <span className="text-error">*</span>
          </label>
          <input
            type="text"
            name="course_name"
            value={formData.course_name}
            onChange={handleChange}
            placeholder="e.g. NEET-UG 2-Year Classroom Program"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            required
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Exam / Program Category
            </label>
            <input
              type="text"
              name="exam_category"
              value={formData.exam_category}
              onChange={handleChange}
              placeholder="e.g. NEET-UG, Banking, UPSC / OPSC"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Delivery Mode
            </label>
            <input
              type="text"
              name="mode"
              value={formData.mode}
              onChange={handleChange}
              placeholder="e.g. Classroom (Offline)"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Subjects Covered
          </label>
          <input
            type="text"
            name="subjects"
            value={formData.subjects}
            onChange={handleChange}
            placeholder="e.g. Physics, Chemistry, Botany, Zoology"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Fee / Price (₹)
          </label>
          <input
            type="number"
            name="price"
            value={formData.price}
            onChange={handleChange}
            placeholder="Leave empty if fee not disclosed"
            min="0"
            step="0.01"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Description
          </label>
          <textarea
            name="description"
            value={formData.description}
            onChange={handleChange}
            placeholder="Program details, batch eligibility, etc."
            rows={2}
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm resize-none"
          />
        </div>

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Syllabus URL
          </label>
          <input
            type="url"
            name="syllabus_url"
            value={formData.syllabus_url}
            onChange={handleChange}
            placeholder="https://example.com/syllabus.pdf"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
          />
        </div>

        <div className="flex justify-end gap-3 pt-4 border-t border-outline-variant/20">
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            className="px-5 py-2.5 rounded-xl font-label font-semibold text-on-surface-variant bg-surface-container-high hover:bg-surface-container-highest transition-colors"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={loading || !isEditor}
            className="px-5 py-2.5 rounded-xl font-label font-semibold text-on-primary bg-primary hover:bg-primary-container transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? 'Saving...' : initialData ? 'Update' : 'Add Course'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default AddCourseModal;
