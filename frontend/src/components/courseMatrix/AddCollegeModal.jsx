import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import { useAuth } from '../../context/AuthContext';
import { addCollege } from '../../api/courseMatrixApi';

const AddCollegeModal = ({ isOpen, onClose, onSuccess, allCourses = [], availableCities = [] }) => {
  const { isEditor } = useAuth();
  const [formData, setFormData] = useState({
    name: '',
    city: '',
    courses_offered: []
  });
  const [courseList, setCourseList] = useState([]);
  const [customCourse, setCustomCourse] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      setFormData({ name: '', city: '', courses_offered: [] });
      setCourseList(allCourses);
      setCustomCourse('');
      setError('');
    }
  }, [isOpen, allCourses]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    if (type === 'checkbox') {
      setFormData(prev => ({
        ...prev,
        courses_offered: checked
          ? [...prev.courses_offered, value]
          : prev.courses_offered.filter(c => c !== value)
      }));
    } else {
      setFormData(prev => ({ ...prev, [name]: value }));
    }
  };

  const handleAddCustomCourse = () => {
    const trimmed = customCourse.trim();
    if (!trimmed) return;
    const existing = courseList.find((c) => c.toLowerCase() === trimmed.toLowerCase());
    const target = existing || trimmed;
    if (!existing) {
      setCourseList((prev) => [...prev, target].sort((a, b) => a.localeCompare(b)));
    }
    setFormData((prev) => ({
      ...prev,
      courses_offered: prev.courses_offered.includes(target)
        ? prev.courses_offered
        : [...prev.courses_offered, target]
    }));
    setCustomCourse('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.name.trim()) {
      setError('College name is required');
      return;
    }
    if (formData.courses_offered.length === 0) {
      setError('Please select or add at least one course offered');
      return;
    }
    setLoading(true);
    setError('');
    try {
      await addCollege({
        name: formData.name.trim(),
        city: formData.city.trim() || null,
        courses_offered: formData.courses_offered,
      });
      onSuccess();
      onClose();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to add college');
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Add New College" maxWidth="max-w-2xl">
      <form onSubmit={handleSubmit} className="space-y-5">
        {error && (
          <div className="bg-error-container text-on-error-container p-4 rounded-xl text-sm font-label">
            {error}
          </div>
        )}

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-2">
            College Name <span className="text-error">*</span>
          </label>
          <input
            type="text"
            name="name"
            value={formData.name}
            onChange={handleChange}
            placeholder="Enter college name"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
            required
          />
        </div>

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-2">
            City
          </label>
          <input
            type="text"
            name="city"
            list="course-matrix-city-suggestions"
            value={formData.city}
            onChange={handleChange}
            placeholder="Enter city (e.g. Berhampur, Ganjam)"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
          />
          {availableCities.length > 0 && (
            <datalist id="course-matrix-city-suggestions">
              {availableCities.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          )}
        </div>

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-3">
            Courses Offered <span className="text-error">*</span>
          </label>
          <div className="bg-surface-container-low p-4 rounded-xl border border-outline-variant/30 max-h-56 overflow-y-auto mb-3">
            {courseList.length === 0 ? (
              <p className="text-on-surface-variant text-sm text-center py-4">
                No existing courses in database yet. Add a course below.
              </p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {courseList.map(course => (
                  <label key={course} className="flex items-center gap-2 cursor-pointer text-on-surface text-sm font-body hover:text-primary transition-colors">
                    <input
                      type="checkbox"
                      name="courses_offered"
                      value={course}
                      checked={formData.courses_offered.includes(course)}
                      onChange={handleChange}
                      className="w-4 h-4 text-primary border-outline rounded focus:ring-primary accent-primary"
                    />
                    <span>{course}</span>
                  </label>
                ))}
              </div>
            )}
          </div>

          <div className="flex gap-2">
            <input
              type="text"
              value={customCourse}
              onChange={(e) => setCustomCourse(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  handleAddCustomCourse();
                }
              }}
              placeholder="Add another course (e.g. M.Sc Data Science)"
              className="flex-1 bg-surface text-on-surface border border-outline-variant rounded-xl px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
            />
            <button
              type="button"
              onClick={handleAddCustomCourse}
              className="px-4 py-2 rounded-xl text-sm font-label font-semibold bg-surface-container-high text-on-surface hover:bg-surface-container-highest transition-colors"
            >
              Add Course
            </button>
          </div>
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
            {loading ? 'Adding...' : 'Add College'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default AddCollegeModal;
