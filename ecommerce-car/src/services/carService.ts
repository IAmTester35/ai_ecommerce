import { supabase } from '../api/supabaseClient';
import { Car, CarFilterParams, SavedCar } from '../types';
import { vndToUsd } from '../utils/currency';

function diversifyCarsByMake(cars: Car[], limit: number): Car[] {
  const buckets = new Map<string, Car[]>();
  for (const car of cars) {
    const key = (car.make || 'unknown').toLowerCase();
    const list = buckets.get(key);
    if (list) {
      list.push(car);
    } else {
      buckets.set(key, [car]);
    }
  }

  const result: Car[] = [];
  const queues = Array.from(buckets.values());
  let round = 0;

  while (result.length < limit) {
    let addedInRound = false;
    for (const queue of queues) {
      if (round < queue.length) {
        result.push(queue[round]);
        addedInRound = true;
        if (result.length >= limit) break;
      }
    }
    if (!addedInRound) break;
    round++;
  }

  return result;
}

export const carService = {
  getTopCars: async (limit = 20): Promise<Car[]> => {
    const fetchLimit = Math.max(limit * 3, 60);
    const { data, error } = await supabase
      .from('cars')
      .select('*, showroom:showrooms(*)')
      .eq('is_active', true)
      .order('year', { ascending: false })
      .order('id', { ascending: true })
      .limit(fetchLimit);

    if (error) {
      console.error('[carService] Error fetching top cars:', error.message);
      throw error;
    }
    return diversifyCarsByMake((data || []) as Car[], limit);
  },

  getCarById: async (carId: string): Promise<Car | null> => {
    if (!carId) return null;
    const { data, error } = await supabase
      .from('cars')
      .select('*, showroom:showrooms(*)')
      .eq('id', carId)
      .maybeSingle();

    if (error) {
      console.error('[carService] Error fetching car details:', error.message);
      return null;
    }
    return data as Car | null;
  },

  getCarsByIds: async (carIds: string[]): Promise<Car[]> => {
    if (!carIds || carIds.length === 0) return [];
    const { data, error } = await supabase
      .from('cars')
      .select('*, showroom:showrooms(*)')
      .in('id', carIds);

    if (error) {
      console.error('[carService] Error fetching cars by IDs:', error.message);
      return [];
    }
    return (data || []) as Car[];
  },

  getCarsWithFilter: async (params: CarFilterParams): Promise<Car[]> => {
    let query = supabase.from('cars').select('*, showroom:showrooms(*)').eq('is_active', true);

    if (params.query) {
      query = query.or(`make.ilike.%${params.query}%,model.ilike.%${params.query}%`);
    }
    if (params.make && params.make !== 'all') {
      query = query.ilike('make', `%${params.make}%`);
    }
    if (params.showroom_id && params.showroom_id !== 'all') {
      query = query.eq('showroom_id', params.showroom_id);
    }
    const filterSpec = {
      engineHp: params.minHp,
      fuelType: params.fuelType !== 'all' ? params.fuelType : undefined,
    };

    if (params.minPrice !== undefined && params.minPrice !== null) {
      const minPriceUsd = vndToUsd(params.minPrice, filterSpec);
      query = query.gte('price', minPriceUsd);
    }
    if (params.maxPrice !== undefined && params.maxPrice !== null) {
      const maxPriceUsd = vndToUsd(params.maxPrice, filterSpec);
      query = query.lte('price', maxPriceUsd);
    }
    if (params.targetYear) {
      query = query.gte('year', params.targetYear);
    }
    if (params.minHp) {
      query = query.gte('engine_hp', params.minHp);
    }
    if (params.fuelType && params.fuelType !== 'all') {
      query = query.ilike('metadata->>fuel_type', `%${params.fuelType}%`);
    }
    if (params.bodyType && params.bodyType !== 'all') {
      query = query.ilike('metadata->>body_type', `%${params.bodyType}%`);
    }

    if (params.sortBy === 'price_asc') {
      query = query.order('price', { ascending: true });
    } else if (params.sortBy === 'price_desc') {
      query = query.order('price', { ascending: false });
    } else if (params.sortBy === 'hp_desc') {
      query = query.order('engine_hp', { ascending: false });
    } else if (params.sortBy === 'year_desc') {
      query = query.order('year', { ascending: false });
    } else {
      query = query.order('year', { ascending: false }).order('id', { ascending: true });
    }

    const limit = params.limit || 50;
    const offset = params.offset || 0;
    query = query.range(offset, offset + limit - 1);

    const { data, error } = await query;
    if (error) {
      console.error('[carService] Error filtering cars:', error.message);
      throw error;
    }
    return (data || []) as Car[];
  },

  getSavedCars: async (userId?: string): Promise<SavedCar[]> => {
    let query = supabase
      .from('saved_cars')
      .select('*, car:cars(*, showroom:showrooms(*))')
      .order('created_at', { ascending: false });

    if (userId) {
      query = query.eq('user_id', userId);
    }

    const { data, error } = await query;
    if (error) {
      console.error('[carService] Error fetching saved cars:', error.message);
      return [];
    }
    return (data || []) as SavedCar[];
  },

  saveCar: async (carId: string, userId?: string): Promise<SavedCar> => {
    const record: Record<string, any> = { car_id: carId };
    if (userId) {
      record['user_id'] = userId;
    }

    const { data, error } = await supabase
      .from('saved_cars')
      .insert([record])
      .select('*, car:cars(*, showroom:showrooms(*))')
      .single();

    if (error) {
      console.error('[carService] Error saving car:', error.message);
      throw error;
    }
    return data as SavedCar;
  },

  unsaveCar: async (carId: string, userId?: string): Promise<void> => {
    let query = supabase.from('saved_cars').delete().eq('car_id', carId);
    if (userId) {
      query = query.eq('user_id', userId);
    }
    const { error } = await query;
    if (error) {
      console.error('[carService] Error unsaving car:', error.message);
    }
  },
};
