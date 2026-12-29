import React, { useState, useEffect, useMemo } from 'react';
import {
  Search,
  MapPin,
  Building2,
  Loader2,
  AlertCircle,
  Plus,
  ChevronRight,
  Phone,
  Globe,
  BookOpen,
  RotateCcw,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import {
  fetchCoachings,
  fetchCities,
  fetchBlocks,
  fetchExamCategories,
} from '../api/coachingApi';
import AddCoachingModal from '../components/coaching/AddCoachingModal';
import CoachingDetailPanel from '../components/coaching/CoachingDetailPanel';

// Currently scoped to Ganjam District, Odisha; structured so multi-district support can be enabled later
const ACTIVE_DISTRICT = 'Ganjam';
const ACTIVE_STATE = 'Odisha';

const formatShortAddress = (c) => {
  const parts = [
    c.street_address,
    c.city,
    c.block_tehsil,
    `${c.district || ACTIVE_DISTRICT}, ${c.state || ACTIVE_STATE}`,
  ].filter(Boolean);
  const base = parts.join(', ');
  return c.pin_code ? `${base} – ${c.pin_code}` : base;
};

const CoachingPage = () => {
  const { isEditor } = useAuth();
  const [coachings, setCoachings] = useState([]);
  const [cities, setCities] = useState([]);
  const [blocks, setBlocks] = useState([]);
  const [examCategories, setExamCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [selectedCity, setSelectedCity] = useState('');
  const [selectedBlock, setSelectedBlock] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedListingType, setSelectedListingType] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  const [selectedCoaching, setSelectedCoaching] = useState(null);
  const [addCoachingModalOpen, setAddCoachingModalOpen] = useState(false);
  const [editingCoaching, setEditingCoaching] = useState(null);

  const loadData = async () => {
    try {
      setLoading(true);
      const [coachingsData, citiesData, blocksData, categoriesData] = await Promise.all([
        fetchCoachings({
          district: ACTIVE_DISTRICT,
          state: ACTIVE_STATE,
          city: selectedCity || undefined,
          block_tehsil: selectedBlock || undefined,
          exam_category: selectedCategory || undefined,
          listing_type: selectedListingType || undefined,
        }),
        fetchCities(ACTIVE_DISTRICT),
        fetchBlocks(ACTIVE_DISTRICT),
        fetchExamCategories(ACTIVE_DISTRICT),
      ]);
      const list = coachingsData.coachings || coachingsData || [];
      setCoachings(list);
      setSelectedCoaching((prev) => {
        if (!prev) return null;
        return list.find((c) => c.id === prev.id) || prev;
      });
      setCities(citiesData || []);
      setBlocks(blocksData || []);
      setExamCategories(categoriesData || []);
      setError(null);
    } catch (err) {
      setError('Failed to load coaching data. Please try again later.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedCity, selectedBlock, selectedCategory, selectedListingType]);

  const filteredCoachings = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return coachings;
    return coachings.filter((coaching) => {
      const courseMatch = (coaching.courses || []).some(
        (course) =>
          course.course_name?.toLowerCase().includes(q) ||
          course.subjects?.toLowerCase().includes(q) ||
          course.exam_category?.toLowerCase().includes(q)
      );
      return (
        coaching.name?.toLowerCase().includes(q) ||
        coaching.street_address?.toLowerCase().includes(q) ||
        coaching.address?.toLowerCase().includes(q) ||
        coaching.city?.toLowerCase().includes(q) ||
        coaching.block_tehsil?.toLowerCase().includes(q) ||
        coaching.pin_code?.toLowerCase().includes(q) ||
        coaching.focus_area?.toLowerCase().includes(q) ||
        courseMatch
      );
    });
  }, [coachings, searchQuery]);

  const hasActiveFilters = Boolean(selectedCity || selectedBlock || selectedCategory || selectedListingType || searchQuery.trim());

  const handleClearFilters = () => {
    setSelectedCity('');
    setSelectedBlock('');
    setSelectedCategory('');
    setSelectedListingType('');
    setSearchQuery('');
  };

  const handleOpenAddModal = () => {
    setEditingCoaching(null);
    setAddCoachingModalOpen(true);
  };

  const handleEditCoaching = (coaching) => {
    setEditingCoaching(coaching);
    setAddCoachingModalOpen(true);
  };

  const handleDeleteCoaching = async (id) => {
    if (!window.confirm('Are you sure you want to delete this coaching center? This will also delete all its courses.')) return;
    try {
      const { deleteCoaching } = await import('../api/coachingApi');
      await deleteCoaching(id);
      setCoachings((prev) => prev.filter((c) => c.id !== id));
      if (selectedCoaching?.id === id) {
        setSelectedCoaching(null);
      }
    } catch (err) {
      console.error('Failed to delete coaching:', err);
      alert('Failed to delete coaching center');
    }
  };

  const handleCoachingSaved = () => {
    setAddCoachingModalOpen(false);
    setEditingCoaching(null);
    loadData();
  };

  const handleCoachingSelect = (coaching) => {
    setSelectedCoaching(coaching);
  };

  const handleCloseDetail = () => {
    setSelectedCoaching(null);
  };

  const handleDetailRefresh = () => {
    loadData();
  };

  return (
    <div className="min-h-screen bg-surface p-6 md:p-12">
      <div className="max-w-7xl mx-auto space-y-8">
        {/* Header Section */}
        <div className="bg-gradient-to-r from-primary to-primary-container p-8 rounded-3xl shadow-md text-on-primary">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-on-primary/15 text-on-primary text-xs font-label font-bold mb-3">
                <MapPin className="w-3.5 h-3.5" />
                Verified District Directory: {ACTIVE_DISTRICT} District, {ACTIVE_STATE}
              </div>
              <h1 className="font-headline text-4xl font-bold mb-3 flex items-center gap-3">
                <Building2 className="w-10 h-10" />
                Coaching Center Finder
              </h1>
              <p className="text-on-primary/90 text-lg max-w-2xl font-body">
                Verified coaching institutes in {ACTIVE_DISTRICT} District, {ACTIVE_STATE} with full locality addresses, PIN codes, competitive exam programs, subjects, and contact information.
              </p>
            </div>
            {isEditor && (
              <button
                onClick={handleOpenAddModal}
                className="bg-on-primary text-primary px-6 py-3 rounded-xl font-label font-semibold flex items-center gap-2 hover:bg-on-primary/90 transition-colors shadow-md self-start md:self-center"
              >
                <Plus className="w-5 h-5" />
                Add Coaching
              </button>
            )}
          </div>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-20 space-y-4">
            <Loader2 className="w-12 h-12 text-primary animate-spin" />
            <p className="text-on-surface-variant font-label text-lg">
              Loading verified coaching institutes in {ACTIVE_DISTRICT} District...
            </p>
          </div>
        ) : error ? (
          <div className="bg-error-container text-on-error-container p-6 rounded-2xl flex items-center gap-4">
            <AlertCircle className="w-8 h-8 flex-shrink-0" />
            <div>
              <h3 className="font-bold font-headline text-lg">Error</h3>
              <p>{error}</p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
            {/* Sidebar Filters */}
            <div className="lg:col-span-1">
              <div className="bg-surface-container-low p-6 rounded-2xl shadow-sm border border-outline-variant/30 sticky top-24 space-y-5">
                <div className="flex items-center justify-between">
                  <h2 className="font-headline text-xl font-semibold text-on-surface">Filters</h2>
                  {hasActiveFilters && (
                    <button
                      onClick={handleClearFilters}
                      className="text-xs font-label font-bold text-primary hover:underline flex items-center gap-1"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      Clear
                    </button>
                  )}
                </div>

                {/* District Scope Disclosure */}
                <div className="p-3 rounded-xl bg-primary-container/10 border border-primary/20">
                  <p className="text-[11px] font-label font-bold uppercase tracking-wider text-primary">
                    Active District Scope
                  </p>
                  <p className="text-sm font-headline font-bold text-on-surface mt-0.5">
                    {ACTIVE_DISTRICT} District, {ACTIVE_STATE}
                  </p>
                </div>

                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Category Type
                  </label>
                  <select
                    value={selectedListingType}
                    onChange={(e) => setSelectedListingType(e.target.value)}
                    className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all text-sm"
                  >
                    <option value="">All (Institutes & Individuals)</option>
                    <option value="Coaching Institute">Coaching Institutes</option>
                    <option value="Individual Tutor">Individual Tutors / Faculty</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Town / City
                  </label>
                  <select
                    value={selectedCity}
                    onChange={(e) => setSelectedCity(e.target.value)}
                    className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all text-sm"
                  >
                    <option value="">All Towns / Cities ({ACTIVE_DISTRICT})</option>
                    {cities.map((city) => (
                      <option key={city} value={city}>{city}</option>
                    ))}
                  </select>
                </div>

                {blocks.length > 0 && (
                  <div>
                    <label className="block text-sm font-label font-bold text-on-surface mb-2">
                      Block / Tehsil
                    </label>
                    <select
                      value={selectedBlock}
                      onChange={(e) => setSelectedBlock(e.target.value)}
                      className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all text-sm"
                    >
                      <option value="">All Blocks / Tehsils</option>
                      {blocks.map((blk) => (
                        <option key={blk} value={blk}>{blk}</option>
                      ))}
                    </select>
                  </div>
                )}

                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Exam / Course Category
                  </label>
                  <select
                    value={selectedCategory}
                    onChange={(e) => setSelectedCategory(e.target.value)}
                    className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all text-sm"
                  >
                    <option value="">All Exams & Programs</option>
                    {examCategories.map((cat) => (
                      <option key={cat} value={cat}>{cat}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Search Institute, Course or PIN
                  </label>
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-on-surface-variant" />
                    <input
                      type="text"
                      placeholder="e.g. Aakash, NEET, 760001..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      className="w-full bg-surface text-on-surface border border-outline rounded-xl pl-9 pr-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all text-sm"
                    />
                  </div>
                </div>

                <div className="pt-4 border-t border-outline-variant/20">
                  <h3 className="font-label text-xs uppercase tracking-wider font-semibold text-on-surface-variant mb-1">
                    Verified Results
                  </h3>
                  <p className="text-on-surface text-lg font-bold">
                    {filteredCoachings.length} coaching institute{filteredCoachings.length !== 1 ? 's' : ''}
                  </p>
                  <p className="text-[11px] text-on-surface-variant mt-1">
                    Missing details (PIN, email, website, or fees) are explicitly marked unavailable instead of assumed.
                  </p>
                </div>
              </div>
            </div>

            {/* Results Area */}
            <div className="lg:col-span-3 space-y-6">
              {selectedCoaching ? (
                <CoachingDetailPanel
                  coaching={selectedCoaching}
                  onClose={handleCloseDetail}
                  onRefresh={handleDetailRefresh}
                  onEditCoaching={handleEditCoaching}
                  onDeleteCoaching={handleDeleteCoaching}
                />
              ) : (
                <div className="bg-surface-container-low p-6 rounded-2xl shadow-sm border border-outline-variant/30">
                  <div className="flex flex-wrap justify-between items-center gap-2 mb-6">
                    <div>
                      <h2 className="font-headline text-2xl font-bold text-on-surface">
                        {ACTIVE_DISTRICT} Coaching Institutes
                      </h2>
                      <p className="text-xs font-body text-on-surface-variant mt-0.5">
                        Click any institute to view its full address breakdown, verified contact details, and all offered courses & subjects.
                      </p>
                    </div>
                  </div>

                  {filteredCoachings.length === 0 ? (
                    <div className="text-center p-12 bg-surface-container-lowest rounded-2xl border-2 border-dashed border-outline-variant/50">
                      <Building2 className="w-16 h-16 text-on-surface-variant/30 mx-auto mb-4" />
                      <h3 className="font-headline text-2xl font-bold text-on-surface-variant mb-2">
                        No Coaching Institutes Found
                      </h3>
                      <p className="text-on-surface-variant font-body max-w-md mx-auto mb-4">
                        No verified coaching centers in {ACTIVE_DISTRICT} District match your current filters.
                      </p>
                      {hasActiveFilters && (
                        <button
                          onClick={handleClearFilters}
                          className="px-4 py-2 rounded-xl bg-primary text-on-primary font-label font-semibold text-sm hover:bg-primary-container transition-colors"
                        >
                          Reset Filters
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {filteredCoachings.map((coaching, idx) => {
                        const courseList = coaching.courses || [];
                        return (
                          <div
                            key={coaching.id}
                            onClick={() => handleCoachingSelect(coaching)}
                            style={{ animationDelay: `${Math.min(idx, 8) * 45}ms` }}
                            className="stagger-item curator-card bg-surface-container-lowest hover:bg-surface-container-low/70 p-5 rounded-2xl shadow-sm border border-outline-variant/35 cursor-pointer flex flex-col justify-between gap-3 group"
                          >
                            <div className="flex items-start gap-3.5">
                              <div className="w-11 h-11 rounded-xl bg-secondary-container text-on-secondary-container flex items-center justify-center font-bold flex-shrink-0 group-hover:scale-110 group-hover:-rotate-3 transition-transform duration-300">
                                <Building2 className="w-5 h-5" />
                              </div>
                              <div className="flex-1 min-w-0">
                                <div className="flex items-start justify-between gap-2">
                                  <h3 className="font-headline font-bold text-on-surface text-base leading-snug group-hover:text-primary transition-colors">
                                    {coaching.name}
                                  </h3>
                                  <ChevronRight className="w-4 h-4 text-on-surface-variant/50 group-hover:text-primary group-hover:translate-x-1 transition-all flex-shrink-0 mt-1" />
                                </div>

                                <div className="flex flex-wrap items-center gap-1.5 mt-1">
                                  <span
                                    className={`px-2 py-0.5 rounded-full text-[10px] font-label font-bold ${
                                      coaching.listing_type === 'Individual Tutor'
                                        ? 'bg-tertiary-container text-on-tertiary-container'
                                        : 'bg-primary-container/15 text-primary'
                                    }`}
                                  >
                                    {coaching.listing_type || 'Coaching Institute'}
                                  </span>
                                  {coaching.focus_area && (
                                    <span className="text-[11px] font-label font-semibold text-primary truncate">
                                      {coaching.focus_area}
                                    </span>
                                  )}
                                </div>

                                <div className="flex items-start gap-1.5 text-on-surface-variant text-xs font-body mt-2">
                                  <MapPin className="w-3.5 h-3.5 flex-shrink-0 mt-0.5 text-primary" />
                                  <span className="line-clamp-2">{formatShortAddress(coaching)}</span>
                                </div>
                              </div>
                            </div>

                            <div className="space-y-2 pt-2 border-t border-outline-variant/20">
                              {/* Course badges */}
                              <div className="flex flex-wrap items-center gap-1.5">
                                <BookOpen className="w-3.5 h-3.5 text-on-surface-variant flex-shrink-0" />
                                {courseList.length > 0 ? (
                                  <>
                                    {courseList.slice(0, 3).map((course) => (
                                      <span
                                        key={course.id}
                                        className="px-2 py-0.5 rounded-full bg-surface-container-high text-on-surface text-[11px] font-label font-semibold truncate max-w-[160px]"
                                        title={course.course_name}
                                      >
                                        {course.exam_category || course.course_name}
                                      </span>
                                    ))}
                                    {courseList.length > 3 && (
                                      <span className="text-[11px] font-label font-bold text-primary">
                                        +{courseList.length - 3} more
                                      </span>
                                    )}
                                  </>
                                ) : (
                                  <span className="text-[11px] text-on-surface-variant italic">
                                    Courses unavailable
                                  </span>
                                )}
                              </div>

                              {/* Contact summary */}
                              <div className="flex flex-wrap items-center gap-3 text-[11px] font-label text-on-surface-variant">
                                <span className="inline-flex items-center gap-1">
                                  <Phone className="w-3 h-3" />
                                  {coaching.phone || 'Phone unavailable'}
                                </span>
                                {coaching.website && (
                                  <span className="inline-flex items-center gap-1 text-primary font-semibold truncate max-w-[170px]">
                                    <Globe className="w-3 h-3 flex-shrink-0" />
                                    {coaching.website.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')}
                                  </span>
                                )}
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Add/Edit Coaching Modal */}
        {addCoachingModalOpen && (
          <AddCoachingModal
            isOpen={addCoachingModalOpen}
            onClose={() => {
              setAddCoachingModalOpen(false);
              setEditingCoaching(null);
            }}
            onSuccess={handleCoachingSaved}
            initialData={editingCoaching}
            defaultDistrict={ACTIVE_DISTRICT}
            defaultState={ACTIVE_STATE}
          />
        )}
      </div>
    </div>
  );
};

export default CoachingPage;
