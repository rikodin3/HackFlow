export interface RecommendationOut {
  id: number;
  user_id: number;
  input_json: {
    skills?: string[];
    domains?: string[];
    location?: string;
  };
  result_json: {
    recommendations: RecommendationItem[];
  };
  created_at: string;
  model_version: string | null;
}

export interface RecommendationItem {
  hackathon_name: string;
  url: string | null;
  confidence: number;
  reason: string;
  suggested_action: 'apply_now' | 'watch' | 'ignore';
}
