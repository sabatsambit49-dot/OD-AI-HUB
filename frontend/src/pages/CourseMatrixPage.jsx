import React, { useState, useEffect, useMemo } from 'react';
import { Search, BookOpen, MapPin, Loader2, AlertCircle, Plus, Building2, RotateCcw } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { fetchCourseMatrix, fetchCities } from '../api/courseMatrixApi';
import AddCollegeModal from '../components/courseMatrix/AddCollegeModal';

const CourseMatrixPage = () => {
  const { isEditor } = useAuth();
  const [data, setData] = useState({ courses: [], colleges: [] });
  const [cities, setCities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedCourse, setSelectedCourse] = useState('');
  const [selectedCity, setSelectedCity] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [addCollegeModalOpen, setAddCollegeModalOpen] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      const [matrixData, citiesData] = await Promise.all([
        fetchCourseMatrix(),
        fetchCities()
      ]);
      setData({
        courses: matrixData?.courses || [],
        colleges: matrixData?.colleges || []
      });
      setCities(citiesData || []);
      setError(null);
    } catch (err) {
      setError('Failed to load course matrix data. Please try again later.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const displayCourses = useMemo(() => data.courses || [], [data.courses]);

  const filteredColleges = useMemo(() => {
    const queryLower = searchQuery.trim().toLowerCase();
    const cityLower = selectedCity.trim().toLowerCase();
    const courseLower = selectedCourse.trim().toLowerCase();

    return (data.colleges || []).filter((college) => {
      const offered = college.courses_offered || [];
      const matchesCourse = !courseLower || offered.some((c) => c.trim().toLowerCase() === courseLower);
      const matchesCity = !cityLower || (college.city && college.city.trim().toLowerCase() === cityLower);
      const matchesSearch = !queryLower || (college.name && college.name.toLowerCase().includes(queryLower));
      return matchesCourse && matchesCity && matchesSearch;
    });
  }, [data.colleges, selectedCourse, selectedCity, searchQuery]);

  const hasActiveFilters = Boolean(selectedCourse || selectedCity || searchQuery.trim());

  const clearFilters = () => {
    setSelectedCourse('');
    setSelectedCity('');
    setSearchQuery('');
  };

  const handleAddCollege = () => {
    setAddCollegeModalOpen(false);
    loadData();
  };

  return (
    <div className="min-h-screen bg-surface p-6 md:p-12">
      <div className="max-w-6xl mx-auto space-y-8">

        {/* Header Section */}
        <div className="bg-gradient-to-r from-primary to-primary-container p-8 rounded-3xl shadow-md text-on-primary">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <h1 className="font-headline text-4xl font-bold mb-4 flex items-center gap-3 text-white">
                <BookOpen className="w-10 h-10" />
                College Course Finder
              </h1>
              <p className="text-on-primary/90 text-lg max-w-2xl font-body">
                Select a course to discover which colleges and institutions offer it. You can further filter the results by searching for a specific college name or city.
              </p>
            </div>
            {isEditor && (
              <button
                onClick={() => setAddCollegeModalOpen(true)}
                className="btn-curator bg-on-primary text-primary px-6 py-3 rounded-xl font-label font-semibold flex items-center gap-2 hover:bg-on-primary/90 transition-colors shadow-md"
              >
                <Plus className="w-5 h-5" />
                Add College
              </button>
            )}
          </div>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-20 space-y-4">
            <Loader2 className="w-12 h-12 text-primary animate-spin" />
            <p className="text-on-surface-variant font-label text-lg">Loading course data...</p>
          </div>
        ) : error ? (
          <div className="bg-error-container text-on-error-container p-6 rounded-2xl flex items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <AlertCircle className="w-8 h-8 flex-shrink-0" />
              <div>
                <h3 className="font-bold font-headline text-lg">Error</h3>
                <p>{error}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={loadData}
              className="px-4 py-2 rounded-xl bg-error text-on-error text-sm font-label font-semibold"
            >
              Retry
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">

            {/* Sidebar Controls — 3 Filters Only */}
            <div className="lg:col-span-1 space-y-6">
              <div className="bg-surface-container-low p-6 rounded-2xl shadow-sm border border-outline-variant/30 sticky top-24">
                <div className="flex items-center justify-between mb-6 gap-2">
                  <h2 className="font-headline text-xl font-semibold text-on-surface">Filter Options</h2>
                  {hasActiveFilters && (
                    <button
                      type="button"
                      onClick={clearFilters}
                      className="inline-flex items-center gap-1 text-xs font-label font-bold text-primary hover:underline"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      Clear Filters
                    </button>
                  )}
                </div>

                <div className="space-y-6">
                  <div>
                    <label htmlFor="matrix-course-filter" className="block text-sm font-label font-bold text-on-surface mb-2">
                      Select Course
                    </label>
                    <select
                      id="matrix-course-filter"
                      value={selectedCourse}
                      onChange={(e) => setSelectedCourse(e.target.value)}
                      className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
                    >
                      <option value="">All Courses</option>
                      {displayCourses.map(course => (
                        <option key={course} value={course}>{course}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor="matrix-city-filter" className="block text-sm font-label font-bold text-on-surface mb-2">
                      City
                    </label>
                    <select
                      id="matrix-city-filter"
                      value={selectedCity}
                      onChange={(e) => setSelectedCity(e.target.value)}
                      className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
                    >
                      <option value="">All Cities</option>
                      {cities.map(city => (
                        <option key={city} value={city}>{city}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor="matrix-college-search" className="block text-sm font-label font-bold text-on-surface mb-2">
                      Search College Name
                    </label>
                    <div className="relative">
                      <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-on-surface-variant" />
                      <input
                        id="matrix-college-search"
                        type="text"
                        placeholder="e.g. Kalam, Aaryan..."
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        className="w-full bg-surface text-on-surface border border-outline rounded-xl pl-10 pr-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
                      />
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Results Area */}
            <div className="lg:col-span-3">
              <div className="space-y-4">
                <div className="flex flex-wrap justify-between items-center mb-6 px-2 gap-4">
                  <h2 className="font-headline text-2xl font-bold text-on-surface">
                    {selectedCourse ? (
                      <>Colleges offering <span className="text-primary">{selectedCourse}</span></>
                    ) : (
                      'All Colleges & Institutions'
                    )}
                  </h2>
                  <div className="flex items-center gap-3 flex-wrap">
                    <span className="bg-primary-container text-on-primary-container px-4 py-1.5 rounded-full font-label font-bold text-sm">
                      {filteredColleges.length} Found
                    </span>
                    {selectedCity && (
                      <span className="bg-secondary-container text-on-secondary-container px-3 py-1.5 rounded-full font-label text-sm flex items-center gap-1.5">
                        <MapPin className="w-3.5 h-3.5" />
                        {selectedCity}
                      </span>
                    )}
                  </div>
                </div>

                {filteredColleges.length === 0 ? (
                  <div className="text-center p-12 bg-surface-container-lowest rounded-2xl border border-outline-variant/30">
                    <Building2 className="w-16 h-16 text-on-surface-variant/30 mx-auto mb-4" />
                    <h3 className="font-headline text-xl font-semibold text-on-surface-variant mb-2">No Colleges Match</h3>
                    <p className="text-on-surface-variant font-body mb-6">
                      No colleges match your current filters. Try changing the course, city, or search query.
                    </p>
                    {hasActiveFilters && (
                      <button
                        type="button"
                        onClick={clearFilters}
                        className="btn-curator inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-primary text-on-primary font-label font-semibold text-sm"
                      >
                        <RotateCcw className="w-4 h-4" />
                        Clear Filters
                      </button>
                    )}
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {filteredColleges.map((college, idx) => (
                      <div
                        key={`${college.source || 'c'}-${college.sl_no ?? idx}-${college.name}`}
                        style={{ animationDelay: `${Math.min(idx, 8) * 35}ms` }}
                        className="stagger-item curator-card bg-surface-container-lowest hover:bg-surface-container-low/70 p-6 rounded-2xl shadow-sm border border-outline-variant/35 flex items-start gap-4"
                      >
                        <div className="w-10 h-10 rounded-full bg-secondary-container text-on-secondary-container flex items-center justify-center font-bold flex-shrink-0">
                          {idx + 1}
                        </div>
                        <div className="flex-1 min-w-0">
                          <h3 className="font-headline font-bold text-on-surface text-lg mb-1 leading-tight">
                            {college.name}
                          </h3>
                          {college.city && (
                            <div className="flex items-center gap-1.5 text-on-surface-variant text-sm font-label mb-3">
                              <MapPin className="w-4 h-4 flex-shrink-0" />
                              <span>{college.city}</span>
                            </div>
                          )}
                          <div className="flex flex-wrap items-center gap-1.5">
                            {(college.courses_offered || []).map((course) => {
                              const isHighlighted = selectedCourse && course.toLowerCase() === selectedCourse.toLowerCase();
                              return (
                                <span
                                  key={course}
                                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-label font-semibold ${
                                    isHighlighted
                                      ? 'bg-primary text-on-primary'
                                      : 'bg-surface-container-high text-on-surface-variant'
                                  }`}
                                >
                                  <BookOpen className="w-3 h-3" />
                                  {course}
                                </span>
                              );
                            })}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

          </div>
        )}

        {/* Add College Modal */}
        <AddCollegeModal
          isOpen={addCollegeModalOpen}
          onClose={() => setAddCollegeModalOpen(false)}
          onSuccess={handleAddCollege}
          allCourses={displayCourses}
          availableCities={cities}
        />
      </div>
    </div>
  );
};

export default CourseMatrixPage;
