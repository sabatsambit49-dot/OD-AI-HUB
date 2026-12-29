import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import { useAuth } from '../../context/AuthContext';

const AddCoachingModal = ({
  isOpen,
  onClose,
  onSuccess,
  initialData,
  defaultDistrict = 'Ganjam',
  defaultState = 'Odisha',
}) => {
  const { isEditor } = useAuth();
  const [formData, setFormData] = useState({
    name: '',
    street_address: '',
    city: '',
    block_tehsil: '',
    district: defaultDistrict,
    state: defaultState,
    pin_code: '',
    phone: '',
    email: '',
    website: '',
    focus_area: '',
    listing_type: 'Coaching Institute',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      if (initialData) {
        setFormData({
          name: initialData.name || '',
          street_address: initialData.street_address || initialData.address || '',
          city: initialData.city || '',
          block_tehsil: initialData.block_tehsil || '',
          district: initialData.district || defaultDistrict,
          state: initialData.state || defaultState,
          pin_code: initialData.pin_code || '',
          phone: initialData.phone || '',
          email: initialData.email || '',
          website: initialData.website || '',
          focus_area: initialData.focus_area || '',
          listing_type: initialData.listing_type || 'Coaching Institute',
        });
      } else {
        setFormData({
          name: '',
          street_address: '',
          city: '',
          block_tehsil: '',
          district: defaultDistrict,
          state: defaultState,
          pin_code: '',
          phone: '',
          email: '',
          website: '',
          focus_area: '',
          listing_type: 'Coaching Institute',
        });
      }
      setError('');
    }
  }, [isOpen, initialData, defaultDistrict, defaultState]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.name.trim()) {
      setError('Coaching institute name is required');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const { createCoaching, updateCoaching } = await import('../../api/coachingApi');
      const payload = {
        ...formData,
        district: formData.district || defaultDistrict,
        state: formData.state || defaultState,
      };
      if (initialData) {
        await updateCoaching(initialData.id, payload);
      } else {
        await createCoaching(payload);
      }
      onSuccess();
      onClose();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          (err.response
            ? `Failed to save coaching (HTTP ${err.response.status})`
            : `Cannot reach the server (${err.message})`)
      );
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={initialData ? 'Edit Coaching Institute' : 'Add Ganjam Coaching Institute'}
      maxWidth="max-w-xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="bg-error-container text-on-error-container p-4 rounded-xl text-sm font-label">
            {error}
          </div>
        )}

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Coaching Institute Name <span className="text-error">*</span>
          </label>
          <input
            type="text"
            name="name"
            value={formData.name}
            onChange={handleChange}
            placeholder="e.g. VANIK (Berhampur Centre)"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            required
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
              Type
            </label>
            <select
              name="listing_type"
              value={formData.listing_type}
              onChange={handleChange}
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            >
              <option value="Coaching Institute">Coaching Institute</option>
              <option value="Individual Tutor">Individual Tutor / Faculty</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
              Exam Focus / Specialization
            </label>
            <input
              type="text"
              name="focus_area"
              value={formData.focus_area}
              onChange={handleChange}
              placeholder="e.g. NEET-UG, IIT-JEE, UPSC / OPSC"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Street / Locality Address
          </label>
          <textarea
            name="street_address"
            value={formData.street_address}
            onChange={handleChange}
            placeholder="Building, floor, road, landmark, locality"
            rows={2}
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm resize-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Town / City
            </label>
            <input
              type="text"
              name="city"
              value={formData.city}
              onChange={handleChange}
              placeholder="e.g. Berhampur"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Block / Tehsil
            </label>
            <input
              type="text"
              name="block_tehsil"
              value={formData.block_tehsil}
              onChange={handleChange}
              placeholder="e.g. Brahmapur Tehsil"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              PIN Code
            </label>
            <input
              type="text"
              name="pin_code"
              value={formData.pin_code}
              onChange={handleChange}
              placeholder="e.g. 760001"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              District
            </label>
            <input
              type="text"
              name="district"
              value={formData.district}
              readOnly
              className="w-full bg-surface-container-low text-on-surface-variant border border-outline-variant rounded-xl px-3 py-2 text-sm cursor-not-allowed"
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              State
            </label>
            <input
              type="text"
              name="state"
              value={formData.state}
              readOnly
              className="w-full bg-surface-container-low text-on-surface-variant border border-outline-variant rounded-xl px-3 py-2 text-sm cursor-not-allowed"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Phone
            </label>
            <input
              type="text"
              name="phone"
              value={formData.phone}
              onChange={handleChange}
              placeholder="+91-..."
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Email
            </label>
            <input
              type="email"
              name="email"
              value={formData.email}
              onChange={handleChange}
              placeholder="Optional official email"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Website
            </label>
            <input
              type="url"
              name="website"
              value={formData.website}
              onChange={handleChange}
              placeholder="https://..."
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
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
            {loading ? 'Saving...' : initialData ? 'Update' : 'Add Coaching'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default AddCoachingModal;
