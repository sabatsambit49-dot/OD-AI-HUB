import api from './client';

export const syllabusApi = {
  getSyllabusByBranch: async (branchId) => {
    return (await api.get(`/syllabus/branch/${branchId}`)).data;
  },
  getSyllabusByAcademicYear: async (academicYearId) => {
    return (await api.get(`/syllabus/academic-year/${academicYearId}`)).data;
  },
  listAll: async (params = {}) => {
    return (await api.get('/syllabus', { params })).data;
  },
  uploadSyllabus: async (formData) => {
    // No manual Content-Type: the browser must add the multipart boundary itself.
    return (await api.post('/syllabus/upload', formData, {
      headers: { 'Content-Type': undefined },
      timeout: 120000,
    })).data;
  },
  updateSyllabus: async (id, data) => {
    return (await api.put(`/syllabus/${id}`, data)).data;
  },
  deleteSyllabus: async (id) => {
    return (await api.delete(`/syllabus/${id}`)).data;
  }
};
